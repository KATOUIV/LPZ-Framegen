/* Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later */
/* (TEST93-TAA) Rotina de PASSAGEM no "apply" do upscaler do jogo (posicao 13 da vtable), injetada no enchimento do segmento RO
 * do jogo (como o sub.c). So le e repassa os 6 argumentos; nada do jogo e alterado. Independente de posicao, sem SSE (os
 * registradores xmm chegam intactos ao original), sem dados proprios: o estado fica em stg + MH_TAA_DATA (struct taa_area).
 * Fatos do upscaler: ViceFX / ps5-mvfg (GPL) - ver o cabecalho de taa.h. Nenhum codigo copiado.
 *
 * Seguranca: o original e chamado por endereco FIXO (TAA_ORIG), entao a rotina repassa mesmo sem a area (frame gen parada,
 * stg liberado, area desligada). Ponteiros do jogo NAO sao seguidos aqui: so c[0..21], b+0x40..+0x1cf e a[0..6], que o proprio
 * apply le/escreve. Os descritores das imagens vem de uma tabela que o injetor resolveu de fora (com a memoria conferida). */
#include "state.h"
#include "taa.h"
typedef uint64_t (*fn6_t)(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);
typedef uint64_t (*fn_dmsize_t)(void);
typedef int (*fn_avdm_t)(int64_t, int64_t, uint64_t, int64_t *, uint64_t *);
typedef int (*fn_avfx_t)(uint64_t *);
__attribute__((section(".text.entry")))
uint64_t taa_apply(uint64_t a, uint64_t b, uint64_t c, uint64_t d, uint64_t e, uint64_t f) {
  struct mh_state *s = (struct mh_state *)MH_STATE_ADDR;
  struct taa_area *A = 0;
  if (s->magic == MH_MAGIC && s->stage == 5 && !s->req_stop && s->stg) {
    A = (struct taa_area *)(s->stg + MH_TAA_DATA);
    if (A->magic != TAA_MAGIC || !A->on) A = 0;
  }
  if (!A || a < 0x10000ULL || b < 0x10000ULL || c < 0x10000ULL) return ((fn6_t)TAA_ORIG)(a, b, c, d, e, f);
  uint32_t k = A->cap_k; int cap = A->mode == 2 && k < A->cap_n && k < TAA_NCAP;
  struct taa_rec *R = &A->rec[cap ? k : TAA_NCAP + (uint32_t)(A->calls & 3)];
  R->seq = 0;
  { uint32_t lo, hi; __asm__ volatile("rdtsc" : "=a"(lo), "=d"(hi)); R->tsc = ((uint64_t)hi << 32) | lo; }
  R->a = a; R->b = b; R->c = c;
  { const volatile uint64_t *ci = (const volatile uint64_t *)c;
#pragma clang loop unroll(disable)
    for (int i = 0; i < 22; i++) R->in[i] = ci[i]; }
  { const volatile uint64_t *bi = (const volatile uint64_t *)(b + 0x58);
#pragma clang loop unroll(disable)
    for (int i = 0; i < 7; i++) R->pre[i] = bi[i]; }
  uint64_t r = ((fn6_t)TAA_ORIG)(a, b, c, d, e, f);
  { const volatile uint64_t *ai = (const volatile uint64_t *)a;
#pragma clang loop unroll(disable)
    for (int i = 0; i < 7; i++) R->res[i] = ai[i]; }
  { const volatile uint32_t *bw = (const volatile uint32_t *)(b + 0x40);
#pragma clang loop unroll(disable)
    for (int i = 0; i < 48; i++) R->bf[i] = bw[i];
    bw = (const volatile uint32_t *)(b + 0x190);
#pragma clang loop unroll(disable)
    for (int i = 0; i < 16; i++) R->bt[i] = bw[i]; }
  R->armed = 0; R->miss = 0;
  if (!A->mem_done) {   /* memoria livre do processo do jogo, uma vez */
    A->mem_done = 1;
    if (A->fn_dmsize) A->dm_pool = ((fn_dmsize_t)A->fn_dmsize)();
    if (A->fn_avail_dm && A->dm_pool) { int64_t at = 0; uint64_t sz = 0; A->rc_dm = ((fn_avdm_t)A->fn_avail_dm)(0, (int64_t)A->dm_pool, 0x4000, &at, &sz); A->dm_free = sz; A->dm_free_at = (uint64_t)at; }
    if (A->fn_avail_flex) { uint64_t sz = 0; A->rc_flex = ((fn_avfx_t)A->fn_avail_flex)(&sz); A->flex_free = sz; }
  }
  if (cap) {
    if (A->gpu && A->tables && s->va) {
      const uint64_t ob[4] = {R->in[0], R->in[1], R->in[5], R->res[0]};
      uint32_t *T = (uint32_t *)(A->tables + (uint64_t)k * A->tbl_sz), miss = 0, nl = A->nlut > TAA_NLUT ? TAA_NLUT : A->nlut;
#pragma clang loop unroll(disable)
      for (int i = 0; i < 4; i++) {
        uint32_t j = 0; while (j < nl && A->lut[j].obj != ob[i]) j++;
        if (j == nl || !ob[i]) { miss |= 1u << i; continue; }
        uint32_t *dst = T + A->tbl_off[i] / 4;
#pragma clang loop unroll(disable)
        for (int q = 0; q < 8; q++) dst[q] = A->lut[j].d[q];
      }
      R->miss = miss;
      if (!miss) { __asm__ volatile("sfence" ::: "memory"); s->taa_arm = k + 1; R->armed = k + 1; }
    }
    A->cap_k = k + 1;
    if (k + 1 >= A->cap_n) A->mode = 3;
  }
  R->seq = ++A->calls;
  return r;
}
