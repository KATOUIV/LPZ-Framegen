/* Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later */
/* (TEST93-TAA) MEDICAO DO UPSCALER DO JOGO (planos/fsr31_teste.md) - lado do injetor. Build de medicao: nao muda a imagem do XRS.
 *
 * Credito (GPL): os fatos sobre o upscaler do jogo (ponteiro do ativo, vtable, posicao 13 = apply e o endereco original, os
 * argumentos, c+0x00/+0x08/+0x28/+0x3d/+0x48, b+0x58..+0x88, b+0xf8, b+0x1c0/+0x1c8, descritor em obj->+8->+0x28->+0x18) vem do
 * ViceFX / ps5-mvfg (Sword), native/m3b3/mvview.inc e native/m3b3/fsr4/fsr4_f2.inc. So enderecos e deslocamentos; nenhum codigo
 * copiado (a rotina, a captura na GPU e o protocolo sao do LPZ).
 *
 * Chave `taa_cap` do tune.txt, lida UMA vez quando o jogo abre (padrao 0). Com 0 nada disto roda: nenhum codigo gravado no
 * jogo, nenhum mprotect, nenhuma troca na vtable, nenhuma memoria, listas do XRS iguais as da TEST92 (este arquivo nao toca
 * nelas em nenhum caso: a captura usa listas PROPRIAS).
 * Com taa_cap 1 a captura fica ARMADA; ela comeca com o arquivo /data/lpz/capturar_taa (conteudo opcional = quadros, 1..16;
 * padrao 16), como a captura da bancada. Durante a captura (e so nela):
 *   1. a rotina taa.c vai para o enchimento do segmento RO do jogo (depois do blob, do INICIO; o sub.c procura do fim);
 *   2. a posicao 13 da vtable e conferida (tem que ser o apply original e o upscaler ativo tem que usar essa vtable) e trocada
 *      (write_code: escrita direta e, se recusada, mprotect + escrita + protecao de volta);
 *   3. aprendizado (~0,4 s): a rotina so anota os ponteiros; o injetor resolve DE FORA o descritor de 32 bytes de cada imagem
 *      (memoria conferida no mapa do processo) e entrega a tabela objeto -> descritor;
 *   4. captura: a cada apply a rotina grava os descritores do quadro na tabela do quadro k e pede a lista k; o flip (blob)
 *      encaixa essa lista por IB ANTES das listas do XRS; o kernel cb_tc copia os recortes, LINEAR, para um slot nas 3 areas
 *      livres do pipe do XRS (as da bancada: nenhuma alocacao nova, nada do orcamento do XRS muda de tamanho); o injetor le cada
 *      slot e o libera (anel) - se nao acompanhar, a captura para com os quadros seguidos que conseguiu;
 *   5. a posicao 13 volta ao original (tambem na saida do injetor), 100 ms de folga, e so entao os arquivos sao escritos.
 * As imagens precisam do XRS gerando com o combo e o Lite desligados (as areas livres sao deles); sem isso sai so o log.
 * Arquivos: /data/lpz/taa<N>.txt (log), taa<N>_rec.bin (registros crus), taa<N>_f<kk>.bin (um slot por quadro). */
#include "taa.h"
#include "taa_bin.h"
#include "taa_off.h"
#include "../lsfg/taa_k.h"
_Static_assert(MH_SUB_DATA + sizeof(struct sub_area) <= MH_TAA_DATA, "taa: area em cima dos dados do sub");
_Static_assert(sizeof TAA_BLOB + 64 + sizeof SUB + 64 + ((sizeof BLOB + 63) & ~63ULL) <= PAD_END - PAD_VA, "taa: sem espaco no enchimento junto do sub");
#define TAA_MISC   0x10000u    /* inicio da area livre 0: controle, marca, codigo, tabelas, listas */
#define TAA_O_CTL  0x0000u
#define TAA_O_MARK 0x1000u
#define TAA_O_CODE 0x2000u
#define TAA_O_TBL  0x3000u
#define TAA_TBL_SZ 0x200u
#define TAA_O_LIST 0x5000u
_Static_assert(TAA_O_CODE + sizeof TC_CODE <= TAA_O_TBL && TAA_O_TBL + TAA_NCAP * TAA_TBL_SZ <= TAA_O_LIST && TAA_O_LIST + 2 * TAA_NCAP * TAA_LIST_SLOT <= TAA_MISC, "taa: area propria");
static int g_taa_key, g_taa_n, g_taa_in; static uint64_t g_taa_code;

static int taa_rd(pid_t pid, uint64_t a, void *o, size_t n) {
  if (a < 0x10000ULL || a >= 0x800000000000ULL || vm_covers(pid, a, n) != 1) return -1;
  return kernel_proc_copyout(pid, (intptr_t)a, o, n) ? -1 : 0;
}
/* descritor de 32 bytes de um objeto de imagem do jogo: obj -> +8 -> +0x28 -> +0x18 (lido de fora, cada passo conferido) */
static int taa_desc(pid_t pid, uint64_t obj, uint32_t d[8]) {
  uint64_t p1 = 0, p2 = 0, p3 = 0; memset(d, 0, 32);
  if (taa_rd(pid, obj + 8, &p1, 8) || taa_rd(pid, p1 + 0x28, &p2, 8) || taa_rd(pid, p2 + 0x18, &p3, 8) || taa_rd(pid, p3, d, 32)) return 0;
  return 1;
}
static void taa_dim(const uint32_t d[8], uint64_t *base, uint32_t *w, uint32_t *h, uint32_t *fmt) {
  *base = ((((uint64_t)(d[1] & 0xffu)) << 32) | d[0]) << 8; *w = ((d[1] >> 30) | ((d[2] & 0xfffu) << 2)) + 1u; *h = ((d[2] >> 14) & 0x3fffu) + 1u; *fmt = (d[1] >> 20) & 0x1ffu;
}
/* 1 = serve para a GPU ler: 2D, tamanho plausivel, memoria mapeada (cal = o mapa do processo lista memoria de GPU?) */
static int taa_desc_ok(pid_t pid, const uint32_t d[8], int cal) {
  uint64_t base; uint32_t w, h, fmt; taa_dim(d, &base, &w, &h, &fmt);
  if (!base || w < 64 || h < 64 || w > 8192 || h > 8192 || (d[3] >> 28) != 9u) return 0;
  if (cal == 1 && vm_covers(pid, base, (uint64_t)w * h * (fmt == 71 ? 8 : 4)) != 1) return 0;   /* (revisao) 8 B/px no formato 71, como a estimativa */
  return 1;
}
static uint64_t taa_code_place(pid_t pid, FILE *f) {
  static uint8_t pad[0x3200]; uint64_t p0 = (PAD_VA + sizeof BLOB + 63) & ~63ULL, n = PAD_END - p0, code = 0;
  if (n > sizeof pad) n = sizeof pad;
  if (kernel_proc_copyout(pid, (intptr_t)p0, pad, n)) { fprintf(f, "taa: leitura do enchimento falhou\n"); return 0; }
  for (uint64_t o = 0; o + sizeof TAA_BLOB + 64 <= n && !code; o += 64) {   /* do INICIO (o sub.c ocupa a partir do fim) */
    if (!memcmp(pad + o + 32, TAA_BLOB, sizeof TAA_BLOB)) { fprintf(f, "taa: rotina ja estava em %#lx\n", p0 + o + 32); return p0 + o + 32; }
    uint64_t k = 0; while (k < sizeof TAA_BLOB + 64 && !pad[o + k]) k++;
    if (k == sizeof TAA_BLOB + 64) code = p0 + o + 32; }
  if (!code) { fprintf(f, "taa: sem vaga zerada de %u bytes no enchimento %#lx..%#lx: nada instalado\n", (unsigned)sizeof TAA_BLOB + 64, p0, p0 + n); return 0; }
  static uint8_t chk[sizeof TAA_BLOB]; int wr = write_code(pid, (intptr_t)code, TAA_BLOB, sizeof TAA_BLOB);
  if (wr || kernel_proc_copyout(pid, (intptr_t)code, chk, sizeof chk) || memcmp(chk, TAA_BLOB, sizeof chk)) { fprintf(f, "taa: rotina nao gravada (rc=%d): nada instalado\n", wr); return 0; }
  fprintf(f, "taa: rotina de %u bytes gravada em %#lx (enchimento do segmento RO)\n", (unsigned)sizeof TAA_BLOB, code);
  return code;
}
static void taa_uninstall(pid_t pid, FILE *f) {
  if (!g_taa_in) return;
  uint32_t z = 0; kernel_proc_copyin(pid, &z, (intptr_t)(g_stg + MH_TAA_DATA + __builtin_offsetof(struct taa_area, on)), 4);
  uint64_t cur = 0, orig = TAA_ORIG; int rc = -9;
  kernel_proc_copyout(pid, (intptr_t)TAA_VT_SLOT, &cur, 8);
  if (cur == g_taa_code + TAA_APPLY_OFF) { rc = write_code(pid, (intptr_t)TAA_VT_SLOT, &orig, 8); kernel_proc_copyout(pid, (intptr_t)TAA_VT_SLOT, &cur, 8); }
  g_taa_in = 0;
  fprintf(f, "taa: posicao 13 devolvida rc=%d (agora %#lx, original %#lx)%s\n", rc, cur, (uint64_t)TAA_ORIG, cur == TAA_ORIG ? "" : " - NAO VOLTOU");
  kernel_proc_copyin(pid, &z, (intptr_t)(MH_STATE_ADDR + __builtin_offsetof(struct mh_state, taa_arm)), 4);
  usleep(100000);   /* uma chamada em curso termina (a rotina fica no enchimento; o original e chamado por endereco fixo) */
}
static int taa_install(pid_t pid, FILE *f) {
  uint64_t act = 0, vp = 0, cur = 0;
  kernel_proc_copyout(pid, (intptr_t)TAA_ACTIVE, &act, 8); kernel_proc_copyout(pid, (intptr_t)TAA_VT_SLOT, &cur, 8);
  if (act >= 0x10000ULL && vm_covers(pid, act, 0x200) == 1) kernel_proc_copyout(pid, (intptr_t)act, &vp, 8);
  if (vp != TAA_VT || cur != TAA_ORIG) {
    fprintf(f, "taa: NAO instalado: upscaler ativo %#lx com vtable %#lx (esperada %#lx), posicao 13 = %#lx (esperado %#lx) - outra versao do jogo, outro upscaler ou outro patch\n",
            act, vp, (uint64_t)TAA_VT, cur, (uint64_t)TAA_ORIG); return 0; }
  if (!g_taa_code) g_taa_code = taa_code_place(pid, f);
  else { static uint8_t chk[sizeof TAA_BLOB]; if (kernel_proc_copyout(pid, (intptr_t)g_taa_code, chk, sizeof chk) || memcmp(chk, TAA_BLOB, sizeof chk)) g_taa_code = taa_code_place(pid, f); }
  if (!g_taa_code) return 0;
  uint64_t mine = g_taa_code + TAA_APPLY_OFF; int prot = kernel_get_vmem_protection(pid, (intptr_t)(TAA_VT_SLOT & ~0x3fffULL), 0x4000);
  int rc = write_code(pid, (intptr_t)TAA_VT_SLOT, &mine, 8);
  kernel_proc_copyout(pid, (intptr_t)TAA_VT_SLOT, &cur, 8);
  if (rc || cur != mine) { uint64_t orig = TAA_ORIG; if (cur != TAA_ORIG) write_code(pid, (intptr_t)TAA_VT_SLOT, &orig, 8);
    fprintf(f, "taa: NAO instalado: a posicao 13 nao aceitou a escrita (rc=%d, ficou %#lx)\n", rc, cur); return 0; }
  g_taa_in = 1;
  fprintf(f, "taa: gancho de passagem instalado: posicao 13 %#lx -> %#lx (protecao da pagina %#x antes, %#x depois)\n", (uint64_t)TAA_ORIG, mine, prot,
          kernel_get_vmem_protection(pid, (intptr_t)(TAA_VT_SLOT & ~0x3fffULL), 0x4000));
  return 1;
}
static uint32_t *taa_list(uint32_t *w, uint64_t cva, uint64_t table, uint64_t mk, uint32_t val, uint32_t k, uint32_t idx, uint32_t g) {
  uint32_t *at = w, v[8];
  at = barrier(at, mk, val);                              /* tudo o que o jogo mandou antes termina primeiro */
  at[0] = 0xc0065800u; at[1] = 0; at[2] = 0xffffffffu; at[3] = 0xffffffu; at[4] = 0; at[5] = 0; at[6] = 0xa; at[7] = (1u << 7) | (1u << 8) | (1u << 9); at += 8;   /* ACQUIRE_MEM: a tabela gravada pela CPU vale ja */
  v[0] = 0; v[1] = 0; v[2] = 0;                           at = sh(at, 0xb810, 3, v);   /* o mesmo comeco das listas do XRS */
  v[0] = 0;                                               at = sh(at, 0xb854, 1, v);
  v[0] = 0;                                               at = sh(at, 0xb8a0, 1, v);
  v[0] = 0xffffffffu; v[1] = 0xffffffffu;                 at = sh(at, 0xb858, 2, v);
  v[0] = 0; v[1] = 0;                                     at = sh(at, 0xb864, 2, v);
  v[0] = 0; v[1] = 0; v[2] = 0; v[3] = 0;                 at = sh(at, 0xb890, 4, v);
  v[0] = TC_KERNEL.lx; v[1] = TC_KERNEL.ly; v[2] = TC_KERNEL.lz; at = sh(at, 0xb81c, 3, v);
  v[0] = (uint32_t)(cva >> 8); v[1] = (uint32_t)(cva >> 40); at = sh(at, 0xb830, 2, v);
  v[0] = TC_KERNEL.rsrc1; v[1] = TC_KERNEL.rsrc2;         at = sh(at, 0xb848, 2, v);
  v[0] = 0; v[1] = 0; v[2] = (uint32_t)table; v[3] = k; v[4] = idx; at = sh(at, 0xb900, 5, v);
  at[0] = 0xc0000000u | (3u << 16) | (0x15u << 8); at[1] = g; at[2] = g; at[3] = 1; at[4] = 0x1u | 0x40u | 0x8000u; at += 5;
  at[0] = 0xc0000000u | (0x46u << 8); at[1] = 0x407u; at += 2;
  return barrier(at, mk, val + 1);                        /* e a captura termina antes do que vem depois (XRS, flip) */
}
static void taa_bdesc(uint32_t *d, uint64_t a, uint32_t sz) { d[0] = (uint32_t)a; d[1] = (uint32_t)(a >> 32) & 0xffffu; d[2] = sz; d[3] = 0x31016facu; }
static float taa_f(uint32_t b) { float v; memcpy(&v, &b, 4); return v; }

static void taa_capture(pid_t pid, FILE *f, struct mh_state *s, int K) {
  if (K < 1 || K > TAA_NCAP) K = TAA_NCAP;
  if (!g_taa_key) { fprintf(f, "taa: captura pedida mas a chave taa_cap estava 0 quando o jogo abriu: nada feito\n"); return; }
  if (s->stage != 5 || s->req_stop || !s->stg || !s->va) { fprintf(f, "taa: recusada (a frame gen nao esta rodando: stage=%d)\n", s->stage); notify("LPZ: TAA capture needs frame generation running"); return; }
  g_stg = s->stg;
  int N = ++g_taa_n; uint64_t AA = s->stg + MH_TAA_DATA;
  static struct taa_area a; memset(&a, 0, sizeof a);
  a.magic = TAA_MAGIC; a.on = 1; a.mode = 1;
  a.fn_dmsize = s->fn_dmsize; a.fn_avail_dm = (uint64_t)sym(pid, "libkernel.sprx", "sceKernelAvailableDirectMemorySize"); a.fn_avail_flex = (uint64_t)sym(pid, "libkernel.sprx", "sceKernelAvailableFlexibleMemorySize");
  if (kernel_proc_copyin(pid, &a, (intptr_t)AA, sizeof a)) { fprintf(f, "taa: area de dados nao gravada: nada instalado\n"); return; }
  fprintf(f, "taa %d: inicio (quadros=%d, area %#lx de %u bytes em stg, memoria livre por %#lx / %#lx)\n", N, K, AA, (unsigned)sizeof a, a.fn_avail_dm, a.fn_avail_flex);
  if (!taa_install(pid, f)) { notify("LPZ: TAA capture could not hook the upscaler (see log)"); return; }
  /* ---- aprendizado: quais objetos de imagem aparecem, e o descritor de cada um (resolvido de fora) */
  static struct taa_lut lut[TAA_NLUT]; int nlut = 0; uint64_t ob4[4] = {0, 0, 0, 0}, seen[40]; int nseen = 0, role[40];   /* role: 0..3 = cor/prof/vetores/saida; 4 = outra das 7 */
  memset(lut, 0, sizeof lut);
  uint64_t calls = 0;
  for (int i = 0; i < 20; i++) { usleep(20000);
    static struct taa_rec rr[4]; if (kernel_proc_copyout(pid, (intptr_t)(AA + __builtin_offsetof(struct taa_area, rec) + TAA_NCAP * sizeof(struct taa_rec)), rr, sizeof rr)) break;
    for (int j = 0; j < 4; j++) { if (!rr[j].seq) continue; if (rr[j].seq > calls) calls = rr[j].seq;
      uint64_t o[18] = {rr[j].in[0], rr[j].in[1], rr[j].in[5], rr[j].res[0]}; for (int q = 0; q < 7; q++) { o[4 + q] = rr[j].res[q]; o[11 + q] = rr[j].pre[q]; }
      for (int q = 0; q < 18; q++) { if (o[q] < 0x10000ULL) continue; int m = 0; while (m < nseen && seen[m] != o[q]) m++;
        if (m == nseen && nseen < 40) { seen[nseen] = o[q]; role[nseen] = q < 4 ? q : 4; nseen++; } else if (m < nseen && q < 4 && role[m] == 4) role[m] = q;
        if (q < 4) ob4[q] = o[q]; } } }
  int cal = g_game[0] ? vm_covers(pid, g_game[0], (uint64_t)g_out_w * g_out_h * 4) : -1;
  char path[96]; snprintf(path, sizeof path, "/data/lpz/taa%d.txt", N); FILE *tx = fopen(path, "w");
#define TL(...) do { fprintf(f, __VA_ARGS__); if (tx) fprintf(tx, __VA_ARGS__); } while (0)
  TL("LPZ medicao do upscaler do jogo %d (%s). Saida %ux%u, formato de tela %u. Chamadas do apply no aprendizado: %lu. Mapa do processo lista memoria de GPU: %s\n",
     N, LPZ_VERSION, g_out_w, g_out_h, g_disp_fmt, calls, cal == 1 ? "sim" : "NAO (memoria das texturas nao conferida)");
  uint32_t RW = 0, RH = 0; uint64_t taa_bytes = 0; int bad4 = 0;
  for (int pass = 0; pass < 2; pass++) for (int m = 0; m < nseen; m++) { if ((role[m] < 4) != (pass == 0)) continue;   /* os 4 papeis primeiro na tabela */
    uint32_t d[8]; int got = taa_desc(pid, seen[m], d), ok = got && taa_desc_ok(pid, d, cal); uint64_t base = 0; uint32_t w = 0, h = 0, fmt = 0; if (got) taa_dim(d, &base, &w, &h, &fmt);
    static const char *rn[5] = {"cor de render (c+0x00)", "profundidade (c+0x08)", "vetores (c+0x28)", "saida do TAA (devolvida[0])", "outra das 7 imagens (b+0x58..+0x88)"};
    uint64_t est = (uint64_t)w * h * (fmt == 71 ? 8 : 4);
    TL("  objeto %#lx %s: %s", seen[m], rn[role[m]], got ? "" : "descritor NAO lido (ponteiro fora do mapa)\n");
    if (got) { TL("%ux%u formato %u base %#lx ~%lu KiB%s | descritor", w, h, fmt, base, est >> 10, ok ? "" : " [NAO serve para a GPU]"); for (int q = 0; q < 8; q++) TL(" %08x", d[q]); TL("\n"); }
    if (got && w >= 64 && h >= 64 && w <= 8192 && h <= 8192 && role[m] != 0 && role[m] != 1 && role[m] != 2) taa_bytes += est;
    if (role[m] == 0 && got) { RW = w; RH = h; }
    if (ok && nlut < TAA_NLUT) { lut[nlut].obj = seen[m]; memcpy(lut[nlut].d, d, 32); nlut++; } else if (role[m] < 4) bad4 = 1; }
  for (int q = 0; q < 4; q++) if (!ob4[q]) bad4 = 1;
  if (RW) TL("resolucao interna do jogo nesta sessao: %ux%u = %.1f%% da saida (o XRS le vetores %ux%u em %#lx e profundidade em %#lx). Imagens do TAA (as 7 de b+0x58..+0x88, historico incluido, sem as entradas): ~%lu KiB (estimativa: 8 B/px no formato 71, 4 B/px nos outros)\n",
            RW, RH, 100.0 * RW / (g_out_w ? g_out_w : 1), g_ext_w[0], g_ext_h[0], g_ext_addr[0], g_ext_addr[1], taa_bytes >> 10);
  /* ---- imagens: so com as 3 areas livres do pipe do XRS (combo e Lite desligados) */
  int gpu = 0; const char *why = "";
  uint32_t X = (uint32_t)tune_num("taa_px", 512.0f), cx = (uint32_t)tune_num("bc_x", g_out_w / 2.0f), cy = (uint32_t)tune_num("bc_y", g_out_h / 2.0f);
  uint32_t nw = 0, nh = 0, SB = 0, ns[3] = {0, 0, 0}, nslot = 0, o0x = 0, o0y = 0, n0x = 0, n0y = 0; uint64_t ar[3] = {0, 0, 0}, M = 0; uint32_t asz[3] = {0, 0, 0};
  if (calls < 3) why = "o apply nao foi chamado (jogo pausado / em menu?)";
  else if (bad4 || !RW) why = "descritor de alguma entrada/saida nao resolvido";
  else if (g_lp != &EXB || !g_bc_ok || g_lite_on) why = "as areas livres do pipe so existem no XRS com o combo e o Lite desligados";
  else {
    for (int r = 0; r < 3; r++) { ar[r] = lp_img_addr(g_bc_img0 + r); asz[r] = BC_RG[r][1] - BC_RG[r][0]; }
    M = ar[0];
    if (X > 1024) X = 1024; if (X > g_out_h) X = g_out_h; X &= ~15u; if (X < 64) X = 64;
    for (;; X -= 16) {
      nw = (((uint64_t)X * RW + g_out_w - 1) / g_out_w + 15) & ~15u; nh = (((uint64_t)X * RH + g_out_h - 1) / g_out_h + 15) & ~15u;
      if (nw > X) nw = X; if (nh > X) nh = X; if (nw > RW) nw = RW & ~15u; if (nh > RH) nh = RH & ~15u;
      SB = (4u * (64u + 3u * X * X + 4u * nw * nh) + 0xfffu) & ~0xfffu;
      ns[0] = (asz[0] - TAA_MISC) / SB; ns[1] = asz[1] / SB; ns[2] = asz[2] / SB;
      if (ns[0] + ns[1] + ns[2] >= (K < 3 ? (uint32_t)K : 3u) || X <= 64) break; }   /* anel de 3 slots no minimo: o recorte encolhe ate caber (512 a 60%, ~480 a 100%) */
    nslot = ns[0] + ns[1] + ns[2]; if (nslot > TAA_NCAP) nslot = TAA_NCAP;
    if (ns[0] > nslot) ns[0] = nslot; if (ns[1] > nslot - ns[0]) ns[1] = nslot - ns[0]; ns[2] = nslot - ns[0] - ns[1];
    o0x = cx > X / 2 ? cx - X / 2 : 0; if (o0x > g_out_w - X) o0x = g_out_w - X; o0y = cy > X / 2 ? cy - X / 2 : 0; if (o0y > g_out_h - X) o0y = g_out_h - X;
    n0x = (uint32_t)((uint64_t)o0x * RW / g_out_w); if (n0x > RW - nw) n0x = RW - nw; n0y = (uint32_t)((uint64_t)o0y * RH / g_out_h); if (n0y > RH - nh) n0y = RH - nh;
    if (!nslot) why = "nem um slot cabe nas areas livres";
    else if (((M + TAA_MISC) >> 32) != (g_va >> 32) || (M & 0xff)) why = "area propria fora da faixa de 4 GiB do pipe";
    else gpu = 1; }
  static uint8_t img[TAA_MISC]; uint32_t lw = 0;
  if (gpu) {
    memset(img, 0, sizeof img); uint32_t *ctl = (uint32_t *)(img + TAA_O_CTL);
    ctl[0] = 0x545A504Cu; ctl[1] = X; ctl[2] = X; ctl[3] = o0x; ctl[4] = o0y; ctl[5] = n0x; ctl[6] = n0y; ctl[7] = nw; ctl[8] = nh; ctl[9] = SB / 4; ctl[10] = nslot; ctl[11] = ns[0]; ctl[12] = ns[1]; ctl[13] = TAA_MISC / 4; ctl[14] = 1;
    memcpy(img + TAA_O_CODE, TC_CODE, sizeof TC_CODE); uint32_t hi = (uint32_t)(g_va >> 32);
    for (uint32_t j = 0; j < TC_NHIPATCH; j++) { uint32_t *w = (uint32_t *)(img + TAA_O_CODE) + TC_HIPATCH[j]; *w = (*w & 0xffff0000u) | (hi & 0xffffu); }
    const struct lp_image *nim = &g_lp->images[g_lp->null_img];
    for (uint32_t k = 0; k < TAA_NCAP; k++) { uint32_t *t = (uint32_t *)(img + TAA_O_TBL + k * TAA_TBL_SZ);   /* RADV: os 6 T (64 B cada) e depois os 4 B (16 B) */
      for (int q = 0; q < 4; q++) tdesc(t + q * 16, lp_img_addr(g_lp->null_img), nim->w, nim->h, 1, 20, nim->sw);   /* a rotina troca pelos do quadro */
      tdesc(t + 4 * 16, g_game[0], g_out_w, g_out_h, 1, g_disp_fmt, 27); tdesc(t + 5 * 16, g_game[1], g_out_w, g_out_h, 1, g_disp_fmt, 27);
      taa_bdesc(t + 96, M + TAA_O_CTL, 4096); for (int r = 0; r < 3; r++) taa_bdesc(t + 100 + 4 * r, ar[r], asz[r]);
      for (uint32_t ix = 0; ix < 2; ix++) { uint32_t *w = (uint32_t *)(img + TAA_O_LIST + (k * 2 + ix) * TAA_LIST_SLOT);
        uint32_t n = (uint32_t)(taa_list(w, M + TAA_O_CODE, M + TAA_O_TBL + k * TAA_TBL_SZ, M + TAA_O_MARK, 0x7A000000u + (uint32_t)N * 0x100u + (k * 2 + ix) * 2, k, ix, X / 16) - w);
        if (n * 4 > TAA_LIST_SLOT || (lw && n != lw)) { gpu = 0; why = "lista maior que o slot"; } lw = n; } }
  }
  if (gpu) {
    static uint8_t rb[TAA_MISC];
    if (upload(pid, M, img, sizeof img, f, "captura do upscaler") != 0 || kernel_proc_copyout(pid, (intptr_t)M, rb, sizeof rb) || memcmp(rb, img, sizeof img)) { gpu = 0; why = "area propria nao gravada / conferencia falhou"; }
  }
  uint8_t *buf = NULL; int inl = 0;
  if (gpu) { buf = malloc((size_t)K * SB); if (!buf) { buf = malloc(SB); inl = 1; } if (!buf) { gpu = 0; why = "sem memoria no injetor"; } }
  if (gpu) {
    uint64_t l0 = M + TAA_O_LIST, t0 = M + TAA_O_TBL; uint32_t v;
    kernel_proc_copyin(pid, &lw, (intptr_t)(MH_STATE_ADDR + __builtin_offsetof(struct mh_state, taa_words)), 4);
    v = 0; kernel_proc_copyin(pid, &v, (intptr_t)(MH_STATE_ADDR + __builtin_offsetof(struct mh_state, taa_arm)), 4);
    kernel_proc_copyin(pid, &l0, (intptr_t)(MH_STATE_ADDR + __builtin_offsetof(struct mh_state, taa_list)), 8);
    kernel_proc_copyin(pid, lut, (intptr_t)(AA + __builtin_offsetof(struct taa_area, lut)), sizeof lut);
    uint32_t tb[5] = {TAA_TBL_SZ, 0, 64, 128, 192};
    kernel_proc_copyin(pid, &t0, (intptr_t)(AA + __builtin_offsetof(struct taa_area, tables)), 8);
    kernel_proc_copyin(pid, tb, (intptr_t)(AA + __builtin_offsetof(struct taa_area, tbl_sz)), sizeof tb);
    uint32_t gn[2] = {1, (uint32_t)nlut}; kernel_proc_copyin(pid, gn, (intptr_t)(AA + __builtin_offsetof(struct taa_area, gpu)), 8);
    TL("imagens: recorte %ux%u do %ux%u em x=%u y=%u; render %ux%u em x=%u y=%u; %u bytes por quadro; %u slots (%u/%u/%u nas areas de %u/%u/%u KiB do pipe do XRS, nenhuma alocacao nova); lista de %u palavras; %s\n",
       X, X, g_out_w, g_out_h, o0x, o0y, nw, nh, n0x, n0y, SB, nslot, ns[0], ns[1], ns[2], asz[0] >> 10, asz[1] >> 10, asz[2] >> 10, lw,
       inl ? "memoria do injetor curta: grava cada quadro direto no arquivo" : "quadros guardados na memoria do injetor ate o fim");
  } else TL("imagens: NAO capturadas (%s); sai so o log dos %d quadros\n", why, K);
  /* ---- captura */
  { uint32_t cn[2] = {(uint32_t)K, 0}, md = 2; kernel_proc_copyin(pid, cn, (intptr_t)(AA + __builtin_offsetof(struct taa_area, cap_n)), 8);
    kernel_proc_copyin(pid, &md, (intptr_t)(AA + __builtin_offsetof(struct taa_area, mode)), 4); }
  int got = 0; uint32_t over = 0;
  if (gpu) {
    for (int i = 0; i < K; i++) { uint32_t sl = (uint32_t)i % nslot, dn = 0; int lim = i ? 1000 : 3000;   /* 0,5 s por quadro (1,5 s no primeiro) */
      for (int w = 0; w < lim && dn != (uint32_t)i + 1; w++) { usleep(500); kernel_proc_copyout(pid, (intptr_t)(M + TAA_O_CTL + (16 + sl) * 4), &dn, 4); }
      if (dn != (uint32_t)i + 1) { TL("quadro %d: a GPU nao fechou o slot %u a tempo (marca %u): captura encerrada com %d quadros seguidos\n", i, sl, dn, got); break; }
      uint64_t sa = sl < ns[0] ? ar[0] + TAA_MISC + (uint64_t)sl * SB : sl < ns[0] + ns[1] ? ar[1] + (uint64_t)(sl - ns[0]) * SB : ar[2] + (uint64_t)(sl - ns[0] - ns[1]) * SB;
      uint8_t *dst = inl ? buf : buf + (size_t)i * SB; int rc = 0;
      for (uint32_t q = 0; q < SB && !rc; q += 1u << 20) rc = kernel_proc_copyout(pid, (intptr_t)(sa + q), dst + q, SB - q > (1u << 20) ? (1u << 20) : SB - q);
      if (rc) { TL("quadro %d: leitura do slot falhou: captura encerrada com %d quadros\n", i, got); break; }
      if (inl) { snprintf(path, sizeof path, "/data/lpz/taa%d_f%02d.bin", N, i); FILE *o = fopen(path, "wb"); if (o) { fwrite(buf, 1, SB, o); fclose(o); } }
      uint32_t z = 0; kernel_proc_copyin(pid, &z, (intptr_t)(M + TAA_O_CTL + (16 + sl) * 4), 4);   /* slot livre para o quadro i + nslot */
      got++; }
    kernel_proc_copyout(pid, (intptr_t)(M + TAA_O_CTL + 15 * 4), &over, 4);
  } else for (int w = 0; w < 150; w++) { uint32_t md = 0; usleep(10000); kernel_proc_copyout(pid, (intptr_t)(AA + __builtin_offsetof(struct taa_area, mode)), &md, 4); if (md == 3) break; }
  taa_uninstall(pid, f);
  { uint64_t z8 = 0; uint32_t z = 0; kernel_proc_copyin(pid, &z8, (intptr_t)(MH_STATE_ADDR + __builtin_offsetof(struct mh_state, taa_list)), 8);
    if (gpu) kernel_proc_copyin(pid, &z, (intptr_t)(M + TAA_O_CTL + 14 * 4), 4); }
  /* ---- arquivos */
  if (kernel_proc_copyout(pid, (intptr_t)AA, &a, sizeof a)) { TL("registros nao lidos\n"); a.cap_k = 0; }
  uint32_t emit = 0, skip = 0; kernel_proc_copyout(pid, (intptr_t)(MH_STATE_ADDR + __builtin_offsetof(struct mh_state, taa_emit)), &emit, 4); kernel_proc_copyout(pid, (intptr_t)(MH_STATE_ADDR + __builtin_offsetof(struct mh_state, taa_skip)), &skip, 4);
  TL("memoria do processo do jogo (medida na 1a chamada, resolucao interna %ux%u): direta total %lu MiB, maior bloco direto livre %lu KiB (rc=%#x), flexivel livre %lu KiB (rc=%#x); o XRS ocupa %lu MiB da direta\n",
     RW, RH, a.dm_pool >> 20, a.dm_free >> 10, a.rc_dm, a.flex_free >> 10, a.rc_flex, s->size >> 20);
  TL("captura: %u registros do apply, %d quadros com imagem (seguidos, a partir do 0); listas encaixadas no flip (total da sessao) %u, puladas %u; slot ocupado visto pela GPU no quadro %d\n",
     a.cap_k, got, emit, skip, (int)over - 1);
  uint32_t nr = a.cap_k > TAA_NCAP ? TAA_NCAP : a.cap_k;
  for (uint32_t i = 0; i < nr; i++) { const struct taa_rec *R = &a.rec[i];
    TL("quadro %2u: chamada %lu tsc %lu | jitter (b+0xf8, depois do apply) %.6f %.6f px de render | contador %u mod %u | corte %u | fov %.5f | pedido %u falta %#x | saida[0] %#lx cor %#lx prof %#lx vet %#lx\n",
       i, R->seq, R->tsc, taa_f(R->bf[46]), taa_f(R->bf[47]), R->bt[14], R->bt[12], (unsigned)((R->in[7] >> 40) & 0xffu), taa_f((uint32_t)R->in[9]), R->armed, R->miss, R->res[0], R->in[0], R->in[1], R->in[5]);
    if (tx) { fprintf(tx, "  c[0..21] hex:"); for (int q = 0; q < 22; q++) fprintf(tx, " %016lx", R->in[q]);
      fprintf(tx, "\n  c[0..21] float (baixo alto):"); for (int q = 0; q < 22; q++) fprintf(tx, " %g %g", taa_f((uint32_t)R->in[q]), taa_f((uint32_t)(R->in[q] >> 32)));
      fprintf(tx, "\n  7 antes:"); for (int q = 0; q < 7; q++) fprintf(tx, " %#lx", R->pre[q]); fprintf(tx, "\n  7 devolvidas:"); for (int q = 0; q < 7; q++) fprintf(tx, " %#lx", R->res[q]);
      fprintf(tx, "\n  b+0x40..+0xff:"); for (int q = 0; q < 48; q++) fprintf(tx, " %08x", R->bf[q]); fprintf(tx, "\n  b+0x190..+0x1cf:"); for (int q = 0; q < 16; q++) fprintf(tx, " %08x", R->bt[q]); fprintf(tx, "\n"); } }
  snprintf(path, sizeof path, "/data/lpz/taa%d_rec.bin", N); { FILE *o = fopen(path, "wb"); if (o) { fwrite(a.rec, sizeof(struct taa_rec), TAA_NCAP, o); fclose(o); } }
  if (gpu && !inl) for (int i = 0; i < got; i++) { snprintf(path, sizeof path, "/data/lpz/taa%d_f%02d.bin", N, i); FILE *o = fopen(path, "wb"); int rc = !o; if (o) { rc = fwrite(buf + (size_t)i * SB, 1, SB, o) != SB; fclose(o); } if (rc) TL("  %s NAO gravado\n", path); }
  if (gpu) TL("arquivos: /data/lpz/taa%d_f00.bin .. f%02d.bin (%u bytes cada, %lu KiB no total) + taa%d_rec.bin (%u bytes) + taa%d.txt\n", N, got - 1, SB, ((uint64_t)got * SB) >> 10, N, (unsigned)(TAA_NCAP * sizeof(struct taa_rec)), N);
  if (tx) { fprintf(tx, "FORMATO taa%d_fKK.bin (little endian, tudo LINEAR): 24 uint de cabecalho: 'LPZT'(0x545A504C), versao 1, quadro k, buffer de tela, x0, y0, largura, altura do recorte na saida, "
      "x0, y0, largura, altura do recorte de render, tamanhos (w | h << 16) das texturas cor, profundidade, vetores, saida do TAA, final, e os deslocamentos em bytes de: final, TAA, cor, profundidade, vetores, fim; slot.\n"
      "final: uint por pixel, R bits 0-9, G 10-19, B 20-29 (imagem da tela com HUD, antes de qualquer coisa do LPZ). TAA e cor: 2 uint por pixel = 4 half (R, G, B, A). profundidade: float32 cru. vetores: uint = 2 half (x, y) crus.\n"
      "taa%d_rec.bin: %d x struct taa_rec (%u bytes; mihawk/taa.h). O jitter de cada quadro e o do registro de mesmo numero (lido DEPOIS do apply).\n", N, N, TAA_NCAP, (unsigned)sizeof(struct taa_rec)); fclose(tx); }
#undef TL
  free(buf);
  notify(got ? "LPZ: TAA frames captured" : "LPZ: TAA log captured (no images, see log)");
}
