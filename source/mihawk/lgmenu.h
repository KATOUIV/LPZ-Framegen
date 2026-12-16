/* (RC13) The new big menu in the Lossless + Guard engine. The player's pack (LG50) only has the old panel menu (ovmenu); the big
 * menu is drawn by XRS's hb2_ovm2 passes (vg_ovm2.comp), which live in EX. lg_menu_add copies those kernels (code + hipatch) from
 * EX into LG50 and appends their passes, exactly as EX runs them:
 *   list 2 (generated frame + the real one shown with frame gen on): blur of the clean real frame (p0, h, v), dim + panel on the
 *   generated frame (dg, o) and on the real frame (d, o);   list 4 (frame gen off / paused): p0, h, v, d, o on the real frame.
 * Their images (atlas, row list, two 512x270 blur rows) alias the panel image of the old menu at the same offsets as in EX (the
 * small menu lends its image to the big one there too), so no memory is added. 4K output only (EX's kernels are 4K); any check
 * that fails leaves LG50 as the pack made it (old menu). */
/* (RC14) the same for the MihawkGen + Guard engine (MGM = a copy of MG/MG1440/MG1080 with the passes added, LP_PIPES[8] when it
 * worked) and at every output size: the menu passes come from the XRS pipe of that size (g_ex_src). When the pipe's own tables
 * would run into its marks/constants/lists (MG), they move to the free tail of its allocation, after the last image. */
struct lgm_store { struct lp_kernel *k; struct lp_image *i; struct lp_pass *p; uint32_t *hi; unsigned char *code; };
static struct lgm_store g_lgm_lg, g_lgm_mg;
static char g_lgm_why[96], g_mgm_why[96];
static char *g_lgm_w = g_lgm_why;
static int lgm_fail(const char *w) { snprintf(g_lgm_w, 96, "%s", w); return 0; }
static int lgm_ov_img(const struct lp_pipe *P) {   /* the ovmenu pass: (target, UI = -11, panel image) */
  for (uint32_t i = 0; i < P->npasses; i++) { const struct lp_pass *p = &P->passes[i];
    if (p->nbind == 3 && p->ref[1] == -11 && p->type[2] == 'B' && p->ref[2] >= 0) return p->ref[2]; }
  return -1;
}
static int lgm_add(struct lp_pipe *L, const struct lp_pipe *X, struct lgm_store *st) {
  if (!L->npasses) return lgm_fail("no pipe");
  for (uint32_t i = 0; i < L->npasses; i++) if (L->passes[i].nbind == 7 && L->passes[i].ref[1] == -11) return lgm_fail("already there");
  /* EX's passes of the big menu, by shape: list 2 = dg (480x270), o (128x128); list 4 = p0 (TPIB), h, v (IIB), d (IBBBTPT) */
  int pdg = -1, po = -1, pp0 = -1, ph = -1, pv = -1, pd = -1;
  for (uint32_t i = 0; i < X->npasses; i++) { const struct lp_pass *p = &X->passes[i];
    if (p->mode == 2 && p->nbind == 7 && !memcmp(p->type, "IBBBTPT", 7) && p->ref[0] == -3 && p->ref[1] == -11) { if (pdg < 0) pdg = (int)i; else if (po < 0) po = (int)i; }
    if (p->mode == 4 && p->nbind == 4 && !memcmp(p->type, "TPIB", 4) && p->ref[0] == -2 && p->ref[3] == -11 && pp0 < 0) pp0 = (int)i;
    if (p->mode == 4 && p->nbind == 3 && !memcmp(p->type, "IIB", 3) && p->ref[2] == -11) { if (ph < 0) ph = (int)i; else if (pv < 0) pv = (int)i; }
    if (p->mode == 4 && p->nbind == 7 && !memcmp(p->type, "IBBBTPT", 7) && p->ref[0] == -2 && pd < 0) pd = (int)i; }
  if (pdg < 0 || po < 0 || pp0 < 0 || ph < 0 || pv < 0 || pd < 0) return lgm_fail("EX menu passes not found");
  if (X == &EX && (X->passes[pdg].gx != 480 || X->passes[po].gx != 128)) return lgm_fail("EX menu passes changed");
  const int SRC[6] = {pp0, ph, pv, pdg, po, pd};   /* kernels 0..5 of the new ones */
  int xov = lgm_ov_img(X), lov = lgm_ov_img(L);
  if (xov < 0 || lov < 0) return lgm_fail("panel image not found");
  const struct lp_image *xb = &X->images[xov], *lb = &L->images[lov];
  if (xb->size != lb->size || xb->w != lb->w || xb->h != lb->h || lb->sw != 0) return lgm_fail("panel image differs");
  /* EX images used by them (>= 0, not samplers): must sit inside EX's panel image */
  int xim[8], nxim = 0;
  for (int s = 0; s < 6; s++) { const struct lp_pass *p = &X->passes[SRC[s]];
    for (int b = 0; b < p->nbind; b++) { int m = p->ref[b]; if (m < 0 || p->type[b] == 'P' || p->type[b] == 'U') continue;
      int j = 0; while (j < nxim && xim[j] != m) j++;
      if (j == nxim) { if (nxim == 8) return lgm_fail("too many images"); const struct lp_image *im = &X->images[m];
        if (im->off < xb->off || im->off + im->size > xb->off + xb->size) return lgm_fail("EX menu image outside the panel"); xim[nxim++] = m; } } }
  /* kernels: code range [off, next offset) */
  uint32_t ko[6], kl[6], tot = 0;
  for (int s = 0; s < 6; s++) { const struct lp_kernel *k = &X->kernels[X->passes[SRC[s]].k]; uint32_t e = X->code_len;
    for (uint32_t j = 0; j < X->nkernels; j++) if (X->kernels[j].off > k->off && X->kernels[j].off < e) e = X->kernels[j].off;
    if (k->scratch || k->npush) return lgm_fail("EX menu kernel layout changed");
    ko[s] = k->off; kl[s] = e - k->off; tot += (kl[s] + 255) & ~255u; }
  uint32_t c0 = (L->code_len + 255) & ~255u, nlen = c0 + tot;
  uint32_t np = L->npasses + 12;
  uint64_t tbn = 2ULL * LP_NVAR * np * L->table_sz, nxt = L->off_images, otb = L->off_tables;
  { const uint64_t R4[4] = {L->off_mark, L->off_const, L->off_stream, L->off_ui}; for (int r = 0; r < 4; r++) if (R4[r] > L->off_tables && R4[r] < nxt) nxt = R4[r]; }
  if (otb + tbn > nxt || nlen > otb) {   /* (RC14) the free tail of the allocation, after the last image (the code may then grow into the old tables) */
    uint64_t ie = 0; for (uint32_t j = 0; j < L->nimages; j++) if (L->images[j].off + (uint64_t)L->images[j].size > ie) ie = L->images[j].off + (uint64_t)L->images[j].size;
    otb = (L->off_images + ie + 0xffff) & ~0xffffULL;
    if (L->scr_waves && otb < L->off_scratch + (uint64_t)L->scr_waves * L->scr_wave && L->off_scratch < otb + tbn) return lgm_fail("no room for the tables (scratch)");
    if (otb + tbn > L->total) return lgm_fail("no room for the tables"); }
  if (nlen > (otb == L->off_tables ? otb : nxt)) return lgm_fail("no room for the code");
  if (L->nkernels + 6 > 255) return lgm_fail("too many kernels");
  struct lp_kernel *K = calloc(L->nkernels + 6, sizeof *K); struct lp_image *I = calloc(L->nimages + (uint32_t)nxim, sizeof *I); struct lp_pass *P = calloc(np, sizeof *P);
  uint32_t *H = malloc((L->nhipatch + X->nhipatch + 1) * 4); unsigned char *C = calloc(1, nlen);
  if (!K || !I || !P || !H || !C) { free(K); free(I); free(P); free(H); free(C); return lgm_fail("out of memory"); }
  memcpy(K, L->kernels, L->nkernels * sizeof *K); memcpy(I, L->images, L->nimages * sizeof *I); memcpy(P, L->passes, L->npasses * sizeof *P);
  memcpy(H, L->hipatch, L->nhipatch * 4); memcpy(C, L->code, L->code_len);
  uint32_t nh = L->nhipatch, at = c0;
  for (int s = 0; s < 6; s++) { K[L->nkernels + s] = X->kernels[X->passes[SRC[s]].k]; K[L->nkernels + s].off = at;
    memcpy(C + at, X->code + ko[s], kl[s]);
    for (uint32_t j = 0; j < X->nhipatch; j++) if (X->hipatch[j] * 4 >= ko[s] && X->hipatch[j] * 4 < ko[s] + kl[s]) H[nh++] = at / 4 + (X->hipatch[j] - ko[s] / 4);
    at += (kl[s] + 255) & ~255u; }
  for (int j = 0; j < nxim; j++) { I[L->nimages + j] = X->images[xim[j]]; I[L->nimages + j].off = lb->off + (X->images[xim[j]].off - xb->off); }
  uint32_t n = L->npasses;
  /* list 2: p0 h v (from the clean real frame), dg o on the generated frame, d o on the real frame; list 4: p0 h v d o */
  static const int8_t ORD2[7] = {0, 1, 2, 3, 4, 5, 4}, ORD4[5] = {0, 1, 2, 5, 4};
  for (int li = 0; li < 2; li++) { const int8_t *o = li ? ORD4 : ORD2; int cnt = li ? 5 : 7;
    for (int q = 0; q < cnt; q++) { int s = o[q]; struct lp_pass r = X->passes[SRC[s]];
      r.k = (uint8_t)(L->nkernels + s); r.mode = li ? 4 : 2; r.cap = 0;
      for (int b = 0; b < r.nbind; b++) { int m = r.ref[b]; if (r.type[b] == 'P' || r.type[b] == 'U') continue;
        if (m >= 0) { int j = 0; while (xim[j] != m) j++; r.ref[b] = (int16_t)(L->nimages + j); } }
      if (!li && (q == 5 || q == 6)) r.ref[0] = -2;   /* d, o on the real frame of list 2 */
      if (!li && q == 4) r.ref[0] = -3;
      if (li && s == 4) r.ref[0] = -2;   /* o on the real frame of list 4 */
      P[n++] = r; } }
  free(st->k); free(st->i); free(st->p); free(st->hi); free(st->code);
  st->k = K; st->i = I; st->p = P; st->hi = H; st->code = C;
  L->kernels = K; L->images = I; L->passes = P; L->hipatch = H; L->code = C;
  L->nkernels += 6; L->nimages += (uint32_t)nxim; L->npasses = n; L->nhipatch = nh; L->code_len = nlen;
  int moved = otb != L->off_tables; L->off_tables = otb;
  snprintf(g_lgm_w, 96, "ok: +6 kernels (%u bytes), +12 passes, %d images inside the panel image%s", tot, nxim, moved ? ", tables moved" : "");
  return 1;
}
static int lg_menu_add(void) { g_lgm_w = g_lgm_why; if (!LG50.npasses) return lgm_fail("no pack");   /* LG50 of the current output (pack section) */
  for (uint32_t i = 0; i < LG50.npasses; i++) if (LG50.passes[i].nbind == 7 && LG50.passes[i].ref[1] == -11) return lgm_fail("already there");
  return lgm_add(&LG50, g_ex_src, &g_lgm_lg); }
/* (RC21e, tune ls_hdr_vet) The Lossless pack counts the drawn area but not the invalid vectors, so the vector copy could not be checked.
 * on: the two counter passes (clear BBB, measure TTTTB: vectors, depth, previous depth, other depth, counters) run the XRS kernels
 * with the same bindings (vg_clear, vg_ext; words 0..5 are the same counts, 6..15 the garbage); off: the pack's own. The image
 * kernels are not touched. Returns 1 when the XRS ones are in use. Only called for the Lossless engine in HDR. */
static const struct lp_image *g_lsv_img0, *g_lsv_img1;   /* the pack's images; the same with the panel image moved down */
/* Room for the copy at any resolution: the panel image (and the menu images inside it) moves over the images of the diagnostic capture,
 * which sit right before it and are only written by a capture. NULL = not possible (the images stay). */
static struct lp_image *lsv_compact(const struct lp_pipe *L) {
  int v = lgm_ov_img(L); if (v < 0) return 0; const struct lp_image *pn = &L->images[v]; uint32_t lo = pn->off;
  for (int j = 0; j < 8; j++) { int c = L->cap_img[j]; if (c > 0 && (uint32_t)c < L->nimages && L->images[c].off < lo) lo = L->images[c].off; }
  if (lo == pn->off || (lo & 0xffff)) return 0;
  for (uint32_t i = 0; i < L->nimages; i++) { const struct lp_image *m = &L->images[i]; int cap = 0; for (int j = 0; j < 8; j++) if (L->cap_img[j] == (int)i && i) cap = 1;
    if (!cap && m->off < pn->off && m->off + m->size > lo) return 0; }   /* a real image in between */
  struct lp_image *I = malloc(L->nimages * sizeof *I); if (!I) return 0; memcpy(I, L->images, L->nimages * sizeof *I); uint32_t p0 = pn->off, p1 = pn->off + pn->size;
  for (uint32_t i = 0; i < L->nimages; i++) if (I[i].off >= p0 && I[i].off < p1) I[i].off -= p0 - lo;
  return I; }
static const unsigned char *g_lsv_code; static int g_lsv_p[2], g_lsv_old[2]; static uint32_t g_lsv_k0;
static int lsv_graft(int on, char *why, size_t n) {
  struct lp_pipe *L = &LG50; const struct lp_pipe *X = &EX; static const char *const TY[2] = {"BBB", "TTTTB"};
  if (!L->npasses) { snprintf(why, n, "no pack"); return 0; }
  if (g_lsv_code != L->code) {   /* first time with this pack */
    if (!on) return 0;
    int xp[2] = {-1, -1}, lp[2] = {-1, -1};
    for (int s = 0; s < 2; s++) { int nb = (int)strlen(TY[s]);
      for (uint32_t i = 0; i < X->npasses; i++) { const struct lp_pass *p = &X->passes[i]; if (xp[s] < 0 && p->mode == 10 && p->nbind == nb && !memcmp(p->type, TY[s], (size_t)nb) && (!s || (p->ref[0] == -20 && p->ref[1] == -21 && p->ref[3] == -26))) xp[s] = (int)i; }
      for (uint32_t i = 0; i < L->npasses; i++) { const struct lp_pass *p = &L->passes[i]; if (lp[s] < 0 && p->mode == 2 && p->nbind == nb && !memcmp(p->type, TY[s], (size_t)nb) && (!s || (p->ref[0] == -20 && p->ref[1] == -21 && p->ref[3] == -26))) lp[s] = (int)i; } }
    if (xp[0] < 0 || xp[1] < 0 || lp[0] < 0 || lp[1] < 0 || L->passes[lp[0]].ref[2] != L->passes[lp[1]].ref[4] || lp[0] > lp[1]) { snprintf(why, n, "passes not found"); return 0; }
    uint32_t ko[2], kl[2], at = (L->code_len + 255) & ~255u, nl = at;
    for (int s = 0; s < 2; s++) { const struct lp_kernel *k = &X->kernels[X->passes[xp[s]].k], *q = &L->kernels[L->passes[lp[s]].k]; uint32_t e = X->code_len;
      if (k->scratch || k->npush != q->npush || k->rsrc2 != q->rsrc2 || k->lx != q->lx || k->ly != q->ly || k->psbc != q->psbc) { snprintf(why, n, "kernel layout differs"); return 0; }
      for (uint32_t j = 0; j < X->nkernels; j++) if (X->kernels[j].off > k->off && X->kernels[j].off < e) e = X->kernels[j].off;
      ko[s] = k->off; kl[s] = e - k->off; nl += (kl[s] + 255) & ~255u; }
    uint64_t lim = L->off_images; const uint64_t R5[5] = {L->off_tables, L->off_mark, L->off_const, L->off_stream, L->off_ui}; for (int q = 0; q < 5; q++) if (R5[q] < lim) lim = R5[q];
    if (nl > lim || L->nkernels + 2 > 255) { snprintf(why, n, "no room for the code"); return 0; }
    struct lp_kernel *K = calloc(L->nkernels + 2, sizeof *K); struct lp_pass *P = malloc(L->npasses * sizeof *P); uint32_t *H = malloc((L->nhipatch + X->nhipatch + 1) * 4); unsigned char *C = calloc(1, nl);
    if (!K || !P || !H || !C) { free(K); free(P); free(H); free(C); snprintf(why, n, "out of memory"); return 0; }
    memcpy(K, L->kernels, L->nkernels * sizeof *K); memcpy(P, L->passes, L->npasses * sizeof *P); memcpy(H, L->hipatch, L->nhipatch * 4); memcpy(C, L->code, L->code_len);
    uint32_t nh = L->nhipatch; g_lsv_k0 = L->nkernels;
    for (int s = 0; s < 2; s++) { K[L->nkernels + (uint32_t)s] = X->kernels[X->passes[xp[s]].k]; K[L->nkernels + (uint32_t)s].off = at; memcpy(C + at, X->code + ko[s], kl[s]);
      for (uint32_t j = 0; j < X->nhipatch; j++) if (X->hipatch[j] * 4 >= ko[s] && X->hipatch[j] * 4 < ko[s] + kl[s]) H[nh++] = at / 4 + (X->hipatch[j] - ko[s] / 4);
      at += (kl[s] + 255) & ~255u; g_lsv_p[s] = lp[s]; g_lsv_old[s] = P[lp[s]].k; }
    L->kernels = K; L->passes = P; L->hipatch = H; L->code = C; L->nkernels += 2; L->nhipatch = nh; L->code_len = nl; g_lsv_code = C;
    g_lsv_img0 = L->images; g_lsv_img1 = lsv_compact(L); }   /* the old arrays stay allocated: the combo may point at them */
  L->images = on && g_lsv_img1 ? g_lsv_img1 : g_lsv_img0;
  for (int s = 0; s < 2; s++) ((struct lp_pass *)L->passes)[g_lsv_p[s]].k = (uint8_t)(on ? (int)g_lsv_k0 + s : g_lsv_old[s]);
  snprintf(why, n, on ? g_lsv_img1 ? "ok (XRS counter kernels, panel moved)" : "ok (XRS counter kernels)" : "pack kernels"); return on;
}
static struct lp_pipe MGM;   /* (RC14) MihawkGen + Guard with the big menu */
static int mg_menu_add(void) {   /* called by lp_set_output (and at start): LP_PIPES[8] = MGM when it worked */
  g_lgm_w = g_mgm_why; const struct lp_pipe *src = lp_out_1440() ? &MG1440 : lp_out_1080() ? &MG1080 : &MG;
  MGM = *src; int ok = lgm_add(&MGM, g_ex_src, &g_lgm_mg);
  LP_PIPES[8] = ok ? &MGM : src; if (IS_MG(g_lp)) g_lp = LP_PIPES[8];
  g_lgm_w = g_lgm_why; return ok; }
