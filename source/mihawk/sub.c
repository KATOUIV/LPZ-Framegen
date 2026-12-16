/* Copyright (C) 2026 LPZ — SPDX-License-Identifier: GPL-3.0-or-later */
/* Hook on the game's sceAgcCbSetShRegisterRangeDirect: the per-frame copy of the motion vectors; see sub.h.
 * sub_new = in use (RC24), sub_shr = the RC22 one (tune gancho 0), sub_meas / sub_org = cost sample. Position
 * independent: runs in the padding of the game's read-only segment, found through the fixed mihawk state.
 * (RC25b) two images, one is loaded per game session: the default one (sub_new + cost sample) and, with -DSUB_OLD, the RC22 hook
 * (sub_shr); both carry the rhythm routines. Together they did not fit (4950 bytes; the real room is 3488) and nothing was installed. */
#include "state.h"
#include "sub.h"
typedef int (*fn_alloc_t)(int64_t, int64_t, uint64_t, uint64_t, int, int64_t *);
typedef int (*fn_map_t)(void **, uint64_t, int, int, int64_t, uint64_t);
typedef uint64_t (*fn_dmsize_t)(void);
typedef int (*fn_release_t)(int64_t, uint64_t);
struct cb4 { uint32_t *bottom, *top, *up, *down; };   /* the game's list (same as in blob.c): up = cursor, down = end of block */
static inline uint32_t dma_pk(uint64_t len) { return (uint32_t)((len + 0xfffffu) >> 20); }
static inline uint32_t *dma(uint32_t *u, uint64_t src, uint64_t dst, uint64_t len, uint32_t h1) {   /* DMA_DATA in 1 MiB pieces */
#pragma clang loop unroll(disable)
  while (len) { uint32_t b = len > 0x100000u ? 0x100000u : (uint32_t)len;
    u[0] = 0xC0055000u;                /* PKT3 DMA_DATA, 7 words */
    u[1] = h1;                         /* [CP_SYNC] | SRC_SEL = address via L2 | DST_SEL = address via L2 */
    u[2] = (uint32_t)src; u[3] = (uint32_t)(src >> 32); u[4] = (uint32_t)dst; u[5] = (uint32_t)(dst >> 32); u[6] = b;
    u += 7; src += b; dst += b; len -= b; }
  return u;
}
#ifdef SUB_OLD
/* sceAgcCbSetShRegisterRangeDirect: counts calls per frame and marks the ones that reset the motion
 * vector memory (register 0x240 with the V# based at the vectors). On a marked call, before the
 * original: allocate the copy area (once) and queue the DMA copy in the list. */
__attribute__((section(".text.shr")))
uint64_t sub_shr(uint64_t *cb, uint64_t reg, const uint32_t *v, uint64_t n) {
  struct mh_state *s = (struct mh_state *)MH_STATE_ADDR;
  struct sub_area *A = (struct sub_area *)(s->stg + MH_SUB_DATA);
  uint64_t fr = s->calls; uint32_t *ins = 0;
  if (fr != A->shr_frame) { A->shr_per_frame[fr & 15] = 0; A->shr_hit_idx[fr & 15] = 0; A->shr_frame = fr; A->shr_cur = 0; }
  A->shr_calls++; A->shr_cur++; A->shr_per_frame[fr & 15] = A->shr_cur; A->shr_reg_last = (uint32_t)reg; A->shr_n_last = (uint32_t)n;
  if (v && n >= 2 && v[0] == A->vb_lo && (v[1] & 0xffffu) == A->vb_hi) {
    A->shr_hits++; A->shr_frame_last = fr;
    A->shr_hit_idx[fr & 15] = (A->shr_hit_idx[fr & 15] << 8) | (A->shr_cur & 0xff);
    for (int q = 0; q < 6; q++) A->shr_cb[q] = cb ? cb[q] : 0;
    if (A->cp_want == 1 && !A->cp_va && !A->cp_rc && A->cp_size) {
      for (int k = 0; k < 2 && !A->cp_va; k++) {   /* try 2 MiB alignment first, then the exact size at 64 KiB */
        uint64_t sz = k ? A->cp_size2 : A->cp_size, al = k ? 0x10000 : 0x200000; int64_t ph = 0; void *va = 0;
        if (!sz) continue;
        int r = ((fn_alloc_t)s->fn_alloc)(0, (int64_t)((fn_dmsize_t)s->fn_dmsize)(), sz, al, 12, &ph);
        if (r >= 0) { r = ((fn_map_t)s->fn_map)(&va, sz, 0x33, 0, ph, al); if (r < 0) ((fn_release_t)s->fn_release)(ph, sz); }
        if (k) A->cp_rc2 = r; else A->cp_rc = r;
        if (r >= 0) { A->cp_phys = ph; A->cp_va = (uint64_t)va; A->cp_size = sz; A->cp_align = al; }
      }
      if (!A->cp_va && !A->cp_rc) A->cp_rc = -1;
    }
    A->after_last = A->after; A->after = 0; A->hit_cb = (uint64_t)cb;
    if (A->rec_on == 2) A->rec_on = 3; else if (A->rec_on == 1) { A->rec_on = 2; A->rec_n = 0; }
    A->ref_last_n = A->ref_n; A->ref_n = 0; A->pend_cb = 0;
  }
  else if (cb && (uint64_t)cb == A->hit_cb) A->after++;
  if (A->rec_on == 2 && cb && (uint64_t)cb == A->hit_cb && A->rec_n < A->rec_max && A->rec_buf) {
    uint32_t *r = (uint32_t *)A->rec_buf + 4u * A->rec_n++;
    r[0] = (uint32_t)reg | ((uint32_t)n << 16); r[1] = (v && n) ? v[0] : 0; r[2] = (v && n > 1) ? v[1] : 0; r[3] = A->after; }
  int doit = 0;
  if (cb && A->pend_cb == (uint64_t)cb) { A->pend_cb = 0; doit = 1; A->ref_done++; }   /* the call right after the chosen reference */
  /* Called ~25k times per frame: search only up to the chosen reference (or 16 before one is chosen). */
  if (A->hi && v && n >= 2 && A->shr_hits && A->ref_n < (A->ref_r && !A->ref_probe ? A->ref_r : 16u)) {   /* (RC19) ref_probe: full count, same copy */   /* look for the vectors' T# in the tables pointed to */
    for (uint32_t i = 0; i + 1 < n; i++) {
      uint64_t p = (uint64_t)v[i] | ((uint64_t)v[i + 1] << 32);
      if (p < A->lo || p + 256 > A->hi || (p & 3)) continue;
      const uint32_t *w = (const uint32_t *)p; A->ref_scans++;
      int hit = 0;
#pragma clang loop unroll(disable)
      for (int k = 0; k < 60; k++) if (w[k] == A->vec_w0 && (w[k + 3] >> 28) >= 8) { hit = 1; break; }
      if (hit) {
        uint32_t r = A->ref_n++;
        if (r < 16) { A->ref_cb[r] = (uint64_t)cb; A->ref_reg[r] = (uint32_t)reg; A->ref_pos[r] = A->after; }
        if (A->ref_r && r + 1 == A->ref_r && cb) A->pend_cb = (uint64_t)cb;
        break; }
    }
  }
  if (doit) {
    if (A->cp_want == 2 && A->cp_dst && A->cp_mdst && cb) {
      struct cb4 *c = (struct cb4 *)cb; uint32_t *u = c->up;
      uint32_t need = 7u * (dma_pk(A->cp_len) + dma_pk(A->cp_mlen)) + (A->cp_mark ? 5u : 0u);
      if (u && c->down && u >= c->bottom && u + need + n + 2 <= c->down) {
        /* (RC3) cp_async: without CP_SYNC the CP does not hold the game's queue for the whole copy (~8-12 MB); the vectors are
         * only rewritten next frame and XRS reads them much later. 0 = the old blocking copy (tune copia_sync 1). */
        uint32_t h1 = A->cp_async ? 0x60300000u : 0xE0300000u;
        u = dma(u, A->cp_src, A->cp_dst, A->cp_len, h1); u = dma(u, A->cp_msrc, A->cp_mdst, A->cp_mlen, h1);
        if (A->cp_mark) { u[0] = 0xC0033700u; u[1] = 0x00100500u;   /* WRITE_DATA: memory (via L2), with confirm */
                          u[2] = (uint32_t)A->cp_mark; u[3] = (uint32_t)(A->cp_mark >> 32); u[4] = (uint32_t)fr; u += 5; }
        c->up = u; ins = u; A->cp_n++; A->cp_frame = fr;
      } else A->cp_skip++;
    }
  }
  uint64_t ret = ((uint64_t (*)(uint64_t *, uint64_t, const uint32_t *, uint64_t))A->shr_fn)(cb, reg, v, n);
  if (ins && ((struct cb4 *)cb)->up != ins + n + 2) A->cp_badcur++;   /* count only */
  return ret;
}

#else
/* ---- (RC24) the same copy, at the same point, without writing anything per call. ----
 * RC22 wrote 6 counters in shared memory on each of the 17-40 thousand calls of a frame, from every thread that builds lists. */
typedef uint64_t (*fn_shr_t)(uint64_t *, uint64_t, const uint32_t *, uint64_t);
#define AREA() ((struct sub_area *)(((struct mh_state *)MH_STATE_ADDR)->stg + MH_SUB_DATA))
#define LD(x) __atomic_load_n(&(x), __ATOMIC_RELAXED)
#define ST(x, v) __atomic_store_n(&(x), (v), __ATOMIC_RELEASE)
#define CREG(reg) ((uint32_t)(reg) - 0x240u < 16u)   /* COMPUTE_USER_DATA_0..15 */
static __attribute__((noinline, minsize)) uint64_t new_slow(uint64_t *cb, uint64_t reg, const uint32_t *v, uint64_t n, struct sub_area *A, int rst) {
  struct mh_state *s = (struct mh_state *)MH_STATE_ADDR; uint32_t *ins = 0; int doit = 0;
  if (rst) {   /* the memory of the vectors starts a new life: new frame */
    uint64_t fr = s->calls; A->shr_hits++; A->shr_frame_last = A->shr_frame = fr; A->hit_cb = (uint64_t)cb;
#pragma clang loop unroll(disable)
    for (int q = 0; q < 6; q++) A->shr_cb[q] = cb ? cb[q] : 0;
    A->ref_last_n = LD(A->q.n);
    uint32_t r = A->ref_r, pr = A->ref_probe;
    A->q.lo = A->lo; A->q.hi = A->hi; A->q.r = r; A->q.flt = A->flt_on && !pr;
    ST(A->q.pend, 0); ST(A->q.n, 0); ST(A->q.lim, A->hi ? (r && !pr ? r : 16u) : 0u);
  } else if (cb && LD(A->q.pend) == (uint64_t)cb) {   /* the call right after the chosen reference, same list: one thread takes it */
    uint64_t e = (uint64_t)cb; doit = __atomic_compare_exchange_n(&A->q.pend, &e, 0, 0, __ATOMIC_ACQ_REL, __ATOMIC_RELAXED); A->ref_done += doit; }
  if (v && n >= 2 && LD(A->q.n) < LD(A->q.lim) && (!A->q.flt || CREG(reg))) {
    uint64_t lo = A->q.lo, hi = A->q.hi; uint32_t w0 = A->q.vec_w0;
    for (uint32_t i = 0; i + 1 < n; i++) {
      uint64_t p = (uint64_t)v[i] | ((uint64_t)v[i + 1] << 32);
      if (p < lo || p + 256 > hi || (p & 3)) continue;
      const uint32_t *w = (const uint32_t *)p; int hit = 0;
#pragma clang loop unroll(disable)
      for (int k = 0; k < 60; k++) if (w[k] == w0 && (w[k + 3] >> 28) >= 8) { hit = 1; break; }
      if (hit) {
        uint32_t r = __atomic_fetch_add(&A->q.n, 1, __ATOMIC_ACQ_REL);
        if (r < 16) { A->ref_cb[r] = (uint64_t)cb; A->ref_reg[r] = (uint32_t)reg; A->ref_pos[r] = 0; }
        if (!CREG(reg)) { A->out_n++; A->out_reg = (uint32_t)reg; }
        if (A->q.r && r + 1 == A->q.r && cb) ST(A->q.pend, (uint64_t)cb);
        break; }
    }
  }
  if (doit && A->cp_want == 2 && A->cp_dst && A->cp_mdst) {   /* same packets as sub_shr */
    struct cb4 *c = (struct cb4 *)cb; uint32_t *u = c->up; uint64_t fr = s->calls;
    uint32_t need = 7u * (dma_pk(A->cp_len) + dma_pk(A->cp_mlen)) + (A->cp_mark ? 5u : 0u);
    if (u && c->down && u >= c->bottom && u + need + n + 2 <= c->down) {
      uint32_t h1 = A->cp_async ? 0x60300000u : 0xE0300000u;
      u = dma(u, A->cp_src, A->cp_dst, A->cp_len, h1); u = dma(u, A->cp_msrc, A->cp_mdst, A->cp_mlen, h1);
      if (A->cp_mark) { u[0] = 0xC0033700u; u[1] = 0x00100500u; u[2] = (uint32_t)A->cp_mark; u[3] = (uint32_t)(A->cp_mark >> 32); u[4] = (uint32_t)fr; u += 5; }
      c->up = u; ins = u; A->cp_n++; A->cp_frame = fr;
    } else A->cp_skip++;
  }
  uint64_t ret = ((fn_shr_t)A->q.fn)(cb, reg, v, n);
  if (ins && ((struct cb4 *)cb)->up != ins + n + 2) A->cp_badcur++;
  return ret;
}
__attribute__((section(".text.new")))
uint64_t sub_new(uint64_t *cb, uint64_t reg, const uint32_t *v, uint64_t n) {
  struct sub_area *A = AREA();
  if (__builtin_expect(v && n >= 2 && v[0] == A->q.vb_lo && (v[1] & 0xffffu) == A->q.vb_hi, 0)) return new_slow(cb, reg, v, n, A, 1);
  uint64_t pend = LD(A->q.pend); int srch = LD(A->q.n) < LD(A->q.lim);
  if (__builtin_expect((srch && (!A->q.flt || CREG(reg))) || (pend && pend == (uint64_t)cb), 0)) return new_slow(cb, reg, v, n, A, 0);
  return ((fn_shr_t)A->q.fn)(cb, reg, v, n);
}
/* cost sample (see sub.h); the thread id is the pointer at fs:0, as in blob.c */
static inline uint64_t clk(void) { uint32_t lo, hi; __asm__ volatile("lfence\n\trdtsc" : "=a"(lo), "=d"(hi)); return ((uint64_t)hi << 32) | lo; }
static __attribute__((noinline, minsize)) struct sub_slot *my_slot(struct sub_area *A) {
  uint64_t tid; __asm__ volatile("mov %%fs:0, %0" : "=r"(tid)); uint32_t h = (uint32_t)((tid >> 6) ^ (tid >> 12));
#pragma clang loop unroll(disable)
  for (uint32_t k = 0; k < 32; k++) { struct sub_slot *e = &A->slot[(h + k) & 31]; uint64_t x = LD(e->tid);
    if (x == tid) return e;
    if (!x && __atomic_compare_exchange_n(&e->tid, &x, tid, 0, __ATOMIC_ACQ_REL, __ATOMIC_RELAXED)) return e; }
  return 0;
}
__attribute__((section(".text.org"), minsize))
uint64_t sub_org(uint64_t *cb, uint64_t reg, const uint32_t *v, uint64_t n) {   /* stands in for the game function during the sample */
  uint64_t a = clk(); struct sub_area *A = AREA(); struct sub_slot *e = my_slot(A);
  uint64_t r = ((fn_shr_t)A->m.real)(cb, reg, v, n);
  if (e && e->armed) e->t_org += clk() - a;
  return r;
}
__attribute__((section(".text.meas"), minsize))
uint64_t sub_meas(uint64_t *cb, uint64_t reg, const uint32_t *v, uint64_t n) {
  struct sub_area *A = AREA(); struct sub_slot *e = my_slot(A); fn_shr_t go = (fn_shr_t)A->m.target;
  if (!e || (e->calls++ & 63)) return go(cb, reg, v, n);
  e->t_org = 0; e->armed = 1; uint64_t t0 = clk(), t1 = clk(), r = go(cb, reg, v, n), d = clk() - t1; e->armed = 0;
  if (d < 200000u) { e->n++; e->tot += d; e->org += e->t_org; e->ovh += t1 - t0; }   /* longer: the thread was switched out */
  return r;
}
#endif
/* ---- rhythm (struct rit in sub.h) ---- */
static inline uint64_t tsc(void) { uint32_t lo, hi; __asm__ volatile("rdtsc" : "=a"(lo), "=d"(hi)); return ((uint64_t)hi << 32) | lo; }
static __attribute__((noinline, minsize)) uint64_t cpu_us(struct rit *R) {   /* CPU time of the calling thread (CLOCK_THREAD_CPUTIME_ID), us; 0 = no reading */
  int64_t ts[2]; ts[0] = ts[1] = 0; if (!R->fn_clock || ((int (*)(int, int64_t *))R->fn_clock)(14, ts)) return 0;
  return (uint64_t)ts[0] * 1000000u + (uint64_t)ts[1] / 1000u; }
__attribute__((section(".text.rpad"), minsize))
void rit_pad(struct mh_state *s) {   /* logic thread, first pad read after a flip */
  if (!s->fg_on || s->stage != 5 || s->req_stop || !s->stg) return;
  struct rit *R = (struct rit *)(s->stg + MH_RIT_DATA); if (R->magic != RIT_MAGIC) return;
  uint64_t tid, t = tsc(), c = cpu_us(R); __asm__ volatile("mov %%fs:0, %0" : "=r"(tid));
  if (tid == R->p_tid) { R->lper = (uint32_t)((t - R->p_tsc) * 1000u / R->t_ms); R->lcpu = c && R->p_cpu ? (uint32_t)(c - R->p_cpu) : 0; } else R->lper = R->lcpu = 0;
  R->p_tid = tid; R->p_tsc = t; R->p_cpu = c;
  uint32_t al = R->al; if (al > 10000) al = 10000;
  if (al && s->fn_usleep) { uint32_t k = R->t_ms; ((int (*)(unsigned))s->fn_usleep)(al); s->al_slept += (uint32_t)((tsc() - t) * 1000u / k); s->al_n++; }   /* nothing of R after the sleep: the area may be gone */
}
__attribute__((section(".text.rflip"), minsize))
void rit_flip(struct mh_state *s, uint32_t r) {   /* flip thread, right after the limiter let the game go */
  struct rit *R = (struct rit *)(s->stg + MH_RIT_DATA); if (!s->stg || R->magic != RIT_MAGIC) return;
  uint64_t e = s->ring[r].tsc, c = cpu_us(R); uint32_t w = s->ring[r].wait_us, held = (uint32_t)((tsc() - e) * 1000u / R->t_ms);
  uint64_t d = (e - s->ring[(r - 1) & 31].tsc) * 1000u / R->t_ms; uint32_t dt = d > 1000000u ? 1000000u : (uint32_t)d;
  struct rit_fr *q = &R->fr[R->i & 63];
  q->dt = dt; q->wait = w; q->al = s->al_slept - R->p_slept; R->p_slept = s->al_slept; q->lper = R->lper; q->lcpu = R->lcpu; q->fcpu = c && R->f_cpu ? (uint32_t)(c - R->f_cpu) : 0; q->over = w && held > w ? held - w : 0; q->pend = s->ring[r].pending;
  R->f_cpu = c; __atomic_store_n(&R->i, R->i + 1, __ATOMIC_RELEASE);
  if (R->fl_fast && s->min_ticks) { int lo = (int32_t)q->pend <= s->fila_max; s->min_ticks = lo ? R->fl_fast : R->fl_full; R->nfast += (uint32_t)lo; }
  if (!R->aut || !R->al_max) { R->al = R->al_max; R->acc = R->low = R->good = R->since = R->full = 0; R->need = R->hold = 150; }
  else if (dt > 60000) R->acc = R->low = R->good = 0;   /* loading, pause, a hitch: says nothing about the pace */
  else {
    int32_t x = (int32_t)dt - 33700; if (x > 1200) x = 1200;   /* one long frame alone never decides */
    x += (int32_t)R->acc; R->acc = x < 0 ? 0 : (uint32_t)x;
    R->low = w < 3000 ? R->low + 1 : 0; R->since++;
    if (R->al && (R->acc >= 2500 || R->low >= 3)) {
      R->hold = R->since < 600 ? (R->hold < 1800 ? R->hold * 2 : 3600) : 150;   /* failed again within 20 s of a raise: wait twice as long (5 s .. 2 min) */
      R->al = R->acc = R->good = R->full = 0; R->need = R->hold; R->cuts++; }
    else if (R->al < R->al_max) {
      R->good = R->acc < 1500 && w >= 6000 ? R->good + 1 : 0;
      if (R->good >= R->need) { R->al += 1000; if (R->al > R->al_max) R->al = R->al_max; R->good = R->since = 0; R->need = 60; R->ups++; } }
    if (R->al > R->al_max) R->al = R->al_max;
  }
  s->al_us = R->al;
}
