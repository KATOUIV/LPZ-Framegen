// (TEST92-BLUR2) tune "blur2": the same motion blur with the same mask on BOTH presented frames.
// mbl2.comp  = vg_sync_mbl (generated frame, mid list) + the blur2 object blur in place of its part 1.
// mbl2r.comp = -DMBL2_REAL: the presented real frame (the game's buffer, real list, after every pass that reads it).
// Mask: things that move on their own, also while the camera moves. The local background is the most common of 12
// vector taps (6 at 64 px, 6 at 160 px) around the centre of the 16x16 block of the group (shared memory, no camera
// model); a pixel is blurred when its vector differs from that background by more than max(6, 0.35 |bg|) px AND it
// moves on screen (|v| > 8 px: the player's character / own car stay sharp). Bit 4: the ground next to / below such
// a thing (5 taps at 32 px: sides and above) takes the thing's relative vector at half weight (its shadow), only when
// the pixel itself is like the background and the neighbour moves on screen.
// Blur: 7 taps along the relative vector (thing minus background), length 0.0625 x strength x |rel|, at most
// 6 x strength px (24 px at strength 4). HUD, overlay, counter and menu pixels are left alone.
// EXT[96] = strength 0..8 (float, written by the injector: 0 = off), EXT[97] = mask (1 generated, 2 real, 4 shadow band).
// (RC9) EXT[217] = "borda" 0..1 (float, 0 = off): near the screen edges (15% of the width at the sides, 8% of the height at top
// and bottom, smooth ramp) and only where the motion is fast (|v| 24..64 px ramp), a short blur along the pixel's own motion
// vector (like a camera motion blur) on both presented frames: hides the flicker of signs/trees/poles leaving the screen.
// With EXT[96] = 0 the generated-frame kernel runs vg_sync_mbl's two parts unchanged and the real-frame kernel returns.
// In: motion vectors, game HUD, EXT, UI (+ vg_sync_decb for the generated frame). In/out: the frame.
// Copyright (C) 2026 LPZ
// SPDX-License-Identifier: GPL-3.0-or-later
#include "common.glsl"
layout(binding = 0) uniform texture2D mvt;   // motion vectors of N+1
layout(binding = 1) uniform texture2D uit;   // game HUD layer
layout(std430, binding = 2) readonly buffer EXTB { uint e[]; } ext;
bool lpz_cnt(ivec2 o) {   // LPZ overlay card box (EXT[1012..1015]), with an 8 px margin: these pixels keep the real frame
	for (uint v = 0u; v < 2u; v++) { uint b1 = ext.e[1013u + 2u * v]; if (b1 == 0u || (ext.e[1000u + 2u * v] & 2u) == 0u) continue; uint b0 = ext.e[1012u + 2u * v];
		if (o.x >= int(b0 & 0xffffu) - PXI(8) && o.y >= int(b0 >> 16u) - PXI(8) && o.x < int(b1 & 0xffffu) + PXI(8) && o.y < int(b1 >> 16u) + PXI(8)) return true; }
	return false; }
layout(std430, binding = 3) readonly buffer UIB { uint w[]; } ui;
// (RC9) player box (key prota): EXT[218] = x0 | y0 << 16, EXT[219] = x1 | y1 << 16 (output px), EXT[220] = tag 'PROT' (written by
// the injector from the rigid detector's boxes, with a margin). Inside it every lens keeps the base XRS output.
bool pbox(vec2 p) { return ext.e[220] == 0x50524F54u && p.x >= float(ext.e[218] & 0xffffu) && p.y >= float(ext.e[218] >> 16u) && p.x < float(ext.e[219] & 0xffffu) && p.y < float(ext.e[219] >> 16u); }
#ifdef MBL2_REAL
layout(binding = 4, rgba8) uniform image2D outi;   // presented real frame (game buffer, counter/menu already drawn)
// Counter glyphs of this frame (2x2 mask of hb2_ovm2_ok in EXT[1024 + v * 7424], slot v = EXT[1010] & 1, as rg_comp).
bool glyph(ivec2 o) {
	uint v = ext.e[1010] & 1u, fl = ext.e[1000u + 2u * v];
	if ((fl & 1u) == 0u || (fl & 2u) != 0u) return false;
	ivec2 q = o - ivec2(int(ext.e[1001u + 2u * v]), 0);
	if (q.x < 0 || q.y < 0 || q.x >= 1024 || q.y >= 928) return false;
	uint i = uint((q.y >> 1) * 512 + (q.x >> 1));
	return ((ext.e[1024u + v * 7424u + (i >> 5u)] >> (i & 31u)) & 1u) != 0u; }
bool ovl(ivec2 o) { return lpz_cnt(o) || glyph(o); }
#else
layout(binding = 4, rgba8) uniform image2D outi;   // generated frame
layout(binding = 5) uniform texture2D dct;   // vg_sync_decb (960x540): r = wbg, a = soft-blend map
bool ovl(ivec2 o) { return lpz_cnt(o); }
#endif
const vec2 OS = vec2(OUT_W, OUT_H);
// Motion vector of the texel under q (4K pixels).
vec2 vat(vec2 q, vec2 s, float k, int RW, int RH) {
	ivec2 p = clamp(ivec2(round((q + 0.5) * s - 0.5)), ivec2(1), ivec2(max(RW - 2, 1), max(RH - 2, 1)));
	return texelFetch(mvt, p, 0).xy * k / s;
}
bool hud(vec2 q) { vec4 u = UITF(clamp(ivec2(q), ivec2(0), ivec2(OUT_W - 1, OUT_H - 1))); return max(u.a, max(u.r, max(u.g, u.b))) >= 0.02; }
#ifndef MBL_LEAN
// Local background vector of the group's 16x16 block: the most common of 12 taps (ties: the outer ring).
shared vec2 s_v[12]; shared uint s_c[12]; shared vec4 s_bg;   // s_bg.xy = background, z = votes of the winner
void bgest(vec2 s, float k, int RW, int RH) {
	uint li = gl_LocalInvocationIndex;
	vec2 gc = vec2(gl_WorkGroupID.xy) * 16.0 + 8.0;
	if (li < 12u) { float r = li < 6u ? PXS(64.0) : PXS(160.0), a = float(li) * 1.0471976 + (li < 6u ? 0.0 : 0.5235988);
		s_v[li] = vat(gc + r * vec2(cos(a), sin(a)), s, k, RW, RH); }
	barrier();
	if (li < 12u) { vec2 a = s_v[li]; float tl = PXS(2.0) + 0.15 * length(a); uint c = 0u;
		for (int j = 0; j < 12; j++) c += length(s_v[j] - a) <= tl ? 1u : 0u;
		s_c[li] = c; }
	barrier();
	if (li == 0u) { uint bc = 0u; int bi = 0; for (int j = 0; j < 12; j++) if (s_c[j] >= bc) { bc = s_c[j]; bi = j; }
		vec2 a = s_v[bi]; float tl = PXS(2.0) + 0.15 * length(a); vec2 m = vec2(0.0); float n = 0.0;
		for (int j = 0; j < 12; j++) if (length(s_v[j] - a) <= tl) { m += s_v[j]; n += 1.0; }
		s_bg = vec4(m / max(n, 1.0), float(bc), 0.0); }
	barrier();
}
// 0..1: moves on screen (|v| > 8 px) and on its own (differs from the background by more than th)
float objw(vec2 v, vec2 bg, float th) { return clamp((length(v) - PXS(8.0)) / PXS(8.0), 0.0, 1.0) * clamp((length(v - bg) - th) / PXS(6.0), 0.0, 1.0); }
// blur2 mask of the 2x2 block at pb: weight wt and blur vector d (relative vector, scaled and capped)
void b2mask(vec2 pb, vec2 s, float k, int RW, int RH, uint msk, float B, out float wt, out vec2 d) {
	wt = 0.0; d = vec2(0.0);
	if (s_bg.z < 4.0) return;   // no clear local background
	vec2 bg = s_bg.xy; float th = max(PXS(6.0), 0.35 * length(bg));
	vec2 v0 = vat(pb, s, k, RW, RH), rv = v0 - bg;
	float w = objw(v0, bg, th);
	if (w <= 0.0 && (msk & 4u) != 0u && length(rv) < th) {   // ground next to / below a moving thing: its shadow
		float bo = 0.0, cn = 0.0; vec2 bv = vec2(0.0);
		for (int j = 0; j < 5; j++) {
			vec2 dir = j == 0 ? vec2(1.0, 0.0) : j == 1 ? vec2(-1.0, 0.0) : j == 2 ? vec2(-0.7071, -0.7071) : j == 3 ? vec2(0.0, -1.0) : vec2(0.7071, -0.7071);
			vec2 vj = vat(pb + PXS(32.0) * dir, s, k, RW, RH); float wj = objw(vj, bg, th);
			cn += wj > 0.5 ? 1.0 : 0.0; if (wj > bo) { bo = wj; bv = vj - bg; } }
		w = 0.5 * min(cn / 2.0, 1.0) * bo; rv = bv;
	}
	float lr = length(rv);
	if (w <= 0.0 || lr < 1.0) return;
	wt = w; d = rv / lr * min(0.0625 * B * lr, PXS(6.0) * B);
}
#endif
// (RC9) "borda": edge band x fast motion -> blur along the pixel's own vector (taken when stronger than the other blurs)
void borda(vec2 pb, vec2 v, float BD, inout float wt, inout vec2 d) {
	float lv = length(v); if (lv < PXS(24.0)) return;
	float ex = min(pb.x, OS.x - pb.x) / (0.15 * OS.x), ey = min(pb.y, OS.y - pb.y) / (0.08 * OS.y);
	float e = 1.0 - smoothstep(0.0, 1.0, clamp(min(ex, ey), 0.0, 1.0));
	float w = BD * e * clamp((lv - PXS(24.0)) / PXS(40.0), 0.0, 1.0);
	if (w > wt) { wt = w; d = v / lv * min(0.25 * lv, PXS(24.0)); }
}
// (RC18 carga_auto) Adaptive load: EXT 35 = 0 -> 1.0 (always, the path as before); 1 = fading out, 2 = fading back in, over 0.5 s of
// GPU clock (99 824 ticks/ms) from EXT 34 (the mid list's start stamp, UI 402, when the host switched). Car shadows B and XRS Smoothing.
float lpz_cg() { uint d = ext.e[35]; if (d == 0u) return 1.0; float x = clamp(float(ui.w[402] - ext.e[34]) * (1.0 / 49912000.0), 0.0, 1.0); return d == 1u ? 1.0 - x : x; }
#ifndef MBL_LEAN
shared uint s_g[6];   // gate words read once per group: the host may rewrite them mid-dispatch, and a wave that left early would leave s_bg unset for the other
void main() {
	ivec2 ob = 2 * ivec2(gl_GlobalInvocationID.xy);
	if (gl_LocalInvocationIndex == 0u) { s_g[0] = ext.e[96]; s_g[1] = ext.e[97]; s_g[2] = ui.w[407]; s_g[4] = ext.e[40] == 0x4C505A31u ? ext.e[217] : 0u; s_g[5] = ext.e[39];
#ifdef MBL2_REAL
		s_g[3] = ui.w[5]; }
#else
		s_g[3] = ui.w[408]; }
#endif
	barrier();
#else
// (RC25 meio_leve 1) blur2 = 0: no background estimate, no shared memory, no barriers; the rest is the same code. The real-frame pass
// only covers the bands where "borda" can act (15% at the sides, 8% at top and bottom).
void main() {
	uint s_g[6]; s_g[0] = 0u; s_g[1] = 0u; s_g[2] = ui.w[407]; s_g[4] = ext.e[40] == 0x4C505A31u ? ext.e[217] : 0u; s_g[5] = ext.e[39];
#ifdef MBL2_REAL
	s_g[3] = ui.w[5];
	const int GX = (OUT_W + 15) / 16, GY = (OUT_H + 15) / 16, BX = (OUT_W * 15 / 100 + 15) / 16 + 1, BY = (OUT_H * 8 / 100 + 15) / 16 + 1, MX = GX - 2 * BX;
	int gi = int(gl_WorkGroupID.y) * 128 + int(gl_WorkGroupID.x); ivec2 gg;
	if (gi < 2 * BX * GY) { gg = ivec2(gi % (2 * BX), gi / (2 * BX)); if (gg.x >= BX) gg.x += MX; }
	else { gi -= 2 * BX * GY; gg = ivec2(BX + gi % MX, gi / MX); if (gg.y >= BY) gg.y += GY - 2 * BY; if (gg.y >= GY) return; }
	ivec2 ob = 2 * (gg * 8 + ivec2(gl_LocalInvocationID.xy));
#else
	ivec2 ob = 2 * ivec2(gl_GlobalInvocationID.xy); s_g[3] = ui.w[408];
#endif
#endif
	if (s_g[5] == 0x43475031u) return;   // (RC20) Adaptive load paused (EXT 39 = 'CGP1'): no blur pass at all (XRS Smoothing, Soft edges, screen edges)
	float CG = lpz_cg();   // (RC20) the Adaptive load fade (1.0 exactly outside it) also takes Soft edges and the screen-edge blur: no pop at the cut
	float B = min(uintBitsToFloat(s_g[0]), 8.0) * CG; uint msk = s_g[1]; float BD = clamp(uintBitsToFloat(s_g[4]), 0.0, 1.0) * CG;
#ifdef MBL2_REAL
	if (s_g[2] != 4u || s_g[3] != 0u) return;   // XRS Sync off, or the full-screen menu is open/closing
	bool r2 = B > 0.0 && (msk & 2u) != 0u;
	if (!r2 && !(BD > 0.0)) return;
	int RW = max(int(ext.e[0]), 1), RH = max(int(ext.e[1]), 1);
	if (ext.e[2] < uint(RW * RH) / 4000u || ext.e[6] * 200u > uint(max(RW / 4, 1) * max(RH / 4, 1))) return;   // static scene or unreliable vectors
	vec2 s = vec2(RW, RH) / OS; float k = float(RW) / float(pc.EW);
#ifndef MBL_LEAN
	if (r2) bgest(s, k, RW, RH);
#endif
	if (ob.x >= OUT_W + min(pc.EW, 0) || ob.y >= OUT_H) return;
	vec2 pb = vec2(ob) + 0.5;
	float wt = 0.0; vec2 d = vec2(0.0);
#ifdef MBL_LEAN
	if (min(min(pb.x, OS.x - pb.x) / (0.15 * OS.x), min(pb.y, OS.y - pb.y) / (0.08 * OS.y)) >= 1.0) return;   // borda = 0 here
#else
	if (r2) b2mask(pb, s, k, RW, RH, msk, B, wt, d);
#endif
	if (BD > 0.0) borda(pb, vat(pb, s, k, RW, RH), BD, wt, d);
#else
	if (s_g[3] == 0u || s_g[2] != 4u) return;
	bool tn = ext.e[40] == 0x4C505A31u;
	float L = tn ? uintBitsToFloat(ext.e[43]) * CG : 0.0, S = tn ? uintBitsToFloat(ext.e[46]) * CG : 0.0;
	bool b2 = B > 0.0, bg2 = b2 && (msk & 1u) != 0u;
	if (b2) L = 0.0;   // blur2 on: it replaces part 1 (no double blur on the same pixels)
	if (!(L > 0.0) && !(S > 0.0) && !bg2 && !(BD > 0.0)) return;
	int RW = max(int(ext.e[0]), 1), RH = max(int(ext.e[1]), 1);
	if (ext.e[2] < uint(RW * RH) / 4000u || ext.e[6] * 200u > uint(max(RW / 4, 1) * max(RH / 4, 1))) return;   // static scene or unreliable vectors
	vec2 s = vec2(RW, RH) / OS; float k = float(RW) / float(pc.EW);
#ifndef MBL_LEAN
	if (bg2) bgest(s, k, RW, RH);
#endif
	if (ob.x >= OUT_W + min(pc.EW, 0) || ob.y >= OUT_H) return;
	vec2 pb = vec2(ob) + 0.5;
	vec2 v0 = vat(pb, s, k, RW, RH); float l0 = length(v0);
#ifdef MBL_LEAN
	if (!(L > 0.0) && l0 <= PXS(8.0)) return;   // Soft edges needs > 8 px, the screen edges > 24 px
#endif
	// Corrective blur: unsure and moving (vg_sync_mbl part 2, unchanged).
	float wc = 0.0; vec2 dc = vec2(0.0);
	if (S > 0.0 && l0 > PXS(8.0)) {
		vec4 dq = texelFetch(dct, clamp(ivec2(pb * 0.25), ivec2(0), ivec2(OQ4W - 1, OQ4H - 1)), 0);
		wc = max(dq.a, 4.0 * dq.r * (1.0 - dq.r)) * clamp((l0 - PXS(8.0)) / PXS(16.0), 0.0, 1.0);
		dc = v0 / l0 * min(0.15 * l0, PXS(2.0) * S);
	}
	float wt = 0.0; vec2 d = vec2(0.0);
	if (L > 0.0) {   // vg_sync_mbl part 1 (only with blur2 off): objects moving on their own with a still camera
		vec2 v = v0; float own = l0, ring = 1.0; bool ok = true;
		if (own < PXS(8.0)) {
			float bo = 0.0; vec2 bv = vec2(0.0); float cn = 0.0;
			for (int j = 0; j < 8; j++) { float a = float(j) * 0.785398; vec2 vj = vat(pb + PXS(24.0) * vec2(cos(a), sin(a)), s, k, RW, RH); float lj = length(vj); cn += lj > PXS(9.0) ? 1.0 : 0.0; if (lj > bo) { bo = lj; bv = vj; } }
			if (bo < PXS(9.0)) ok = false;
			v = bv; own = bo; ring = 0.5 * min(cn / 3.0, 1.0);
		}
		if (ok) {
			int nm = 0;
			for (int j = 0; j < 16; j++) nm += length(vat(OS * vec2(0.2 + 0.2 * float(j & 3), 0.2 + 0.2 * float(j >> 2)), s, k, RW, RH)) > PXS(6.0) ? 1 : 0;
			if (nm <= 6) {
				if (ring < 1.0) wt = ring * clamp((own - PXS(8.0)) / PXS(8.0), 0.0, 1.0);
				else { for (int j = 0; j < 5; j++) { vec2 o = j == 0 ? vec2(0.0) : vec2(j == 1 ? PXS(4.0) : (j == 2 ? -PXS(4.0) : 0.0), j == 3 ? PXS(4.0) : (j == 4 ? -PXS(4.0) : 0.0));
					wt += clamp((length(vat(pb + o, s, k, RW, RH)) - PXS(8.0)) / PXS(8.0), 0.0, 1.0); } wt *= 0.2; }
				d = v / own * min(0.25 * own, PXS(2.0) * L * (1.0 + clamp((own - PXS(24.0)) / PXS(48.0), 0.0, 1.0)));
			}
		}
	}
#ifndef MBL_LEAN
	if (bg2) b2mask(pb, s, k, RW, RH, msk, B, wt, d);
#endif
	if (wc > wt) { wt = wc; d = dc; }
	if (BD > 0.0) borda(pb, v0, BD, wt, d);
#endif
	if (wt <= 0.0) return;
	if (hud(pb + 0.5 * d) || hud(pb - 0.5 * d)) return;
	for (int i = 0; i < 4; i++) {
		ivec2 o = ob + ivec2(i & 1, i >> 1);
		if (ovl(o)) continue;   // overlay / counter
		if (pbox(vec2(o))) continue;   // (RC9) player box: no lens
		if (ui.w[0] != 0u && ui.w[2] != 0u && o.x >= OPX(2570) && o.x < OPX(2570) + OPX(1200) && o.y >= OPX(340) && o.y < OPX(340) + OPX(1464)) continue;   // menu
		if (hud(vec2(o))) continue;
		vec4 c = imageLoad(outi, o); vec3 a = vec3(0.0);
		for (int j = 0; j < 7; j++) { ivec2 q = clamp(ivec2(round(vec2(o) + (float(j) / 6.0 - 0.5) * d)), ivec2(0), ivec2(OUT_W - 1, OUT_H - 1)); a += ovl(q) ? c.rgb : imageLoad(outi, q).rgb; }   // taps on the overlay use the pixel itself
		GSTORE(outi, o, vec4(mix(c.rgb, a / 7.0, wt), c.a));
	}
}
