"""(TEST94) helper used once: output-size edits of vg_ovm2.comp, hb2_cmclr.comp and the weight sampling of lap / lap2.
Run from xrs/: python -I sizes/ed3.py"""
import sys
HDR = ('// (TEST94) output size: same macros as lpz_out.glsl (this file has no includes; 4K defaults = today\'s code)\n'
       '#ifndef OUT_W\n#define OUT_W 3840\n#define OUT_H 2160\n#endif\n#define OQ8W (OUT_W / 8)\n#define OQ8H (OUT_H / 8)\n#define OPX(x) ((x) * OUT_W / 3840)\n')
SMALL_MAIN = r'''#if OUT_W != 3840
// (TEST94) smaller output: the list, the atlas and the UI words stay in 4K pixels (menu_gpu.h does not change). Each output
// pixel averages 2x2 points of its footprint in the 4K layout (at 1080p exactly the 2x2 box of 4K pixels); the tile is looked
// up per point. The glyph mask (OVLK) and the counter origin are in output pixels (hb2_cmclr writes the same origin).
void main() {
	const float S4 = 3840.0 / float(OUT_W);
#ifdef OVL
	uint st5 = 1u;
	if ((ui.w[7] & 1u) == 0u || ui.w[0] != 0u || ui.w[5] != 0u) return;
#ifdef OVLR
	if ((ui.w[7] & 4u) != 0u) return;
#endif
#ifdef OVLP
	if ((ui.w[7] & 4u) == 0u) return;
#endif
	LB = ui.w[8];
	int x0 = OPX(int(ui.w[4]));
	ivec2 q = ivec2(gl_GlobalInvocationID.xy) + ivec2(x0, 0); ivec2 sz = ivec2(OUT_W, OUT_H); if (q.x >= sz.x || q.y >= sz.y) return;
#else
	uint st5 = ui.w[5];
	if (st5 == 0u) return;
	LB = ui.w[6];
	ivec2 q = ivec2(gl_GlobalInvocationID.xy); ivec2 sz = ivec2(OUT_W, OUT_H); if (q.x >= sz.x || q.y >= sz.y) return;
#endif
#ifdef VG_GEN
	if (st5 == 2u) { imageStore(target, q, vec4(texelFetch(curt, q, 0).rgb, 1)); return; }
#endif
	if (st5 != 1u || L_.w[LB + 0] != 0x314C474Du) return;
	vec3 c0;
	if (L_.w[LB + 8] != 0u) {
		vec2 po = vec2(q) + 0.5;
		c0 = textureLod(sampler2D(blr, lin), vec2(min(po.x / 8.0, float(OQ8W) - 0.5) / float(textureSize(sampler2D(blr, lin), 0).x), po.y / float(sz.y)), 0.0).rgb;
		uint bg = L_.w[LB + 9]; vec3 bc = vec3(float(bg & 255u), float((bg >> 8) & 255u), float((bg >> 16) & 255u)) / 255.0;
		float a0 = uintBitsToFloat(L_.w[LB + 10]), a1 = uintBitsToFloat(L_.w[LB + 11]), xa = uintBitsToFloat(L_.w[LB + 12]), xb = uintBitsToFloat(L_.w[LB + 13]);
		float x10 = floor(float(q.x) * S4 / 2.0) * 2.0;
		float a = floor(a0 - (a0 - a1) * max(0.0, x10 - xa) / (xb - xa)) / 255.0;
		c0 = mix(c0, bc, a);
	} else c0 = imageLoad(target, q).rgb;
	uint tile = L_.w[LB + 4], tw = L_.w[LB + 2], oT = L_.w[LB + 5], oI = L_.w[LB + 6], oC = L_.w[LB + 7];
	vec3 acc = vec3(0.0);
#ifdef OVL
	bool hit = false; float hk = ui.w[3] != 0u ? 0.58 : 1.0;
#endif
	for (int sj = 0; sj < 4; sj++) {
		vec2 p = (vec2(q) + vec2(0.25 + 0.5 * float(sj & 1), 0.25 + 0.5 * float(sj >> 1))) * S4;   // point in the 4K layout
		uint te = L_.w[LB + oT + (uint(p.y) / tile) * tw + uint(p.x) / tile], st = te & 0xfffffu, n = te >> 20;
		vec3 c = c0;
		for (uint j = 0u; j < n; j++) {
			uint ii = st + j; uint id = (L_.w[LB + oI + (ii >> 1)] >> ((ii & 1u) * 16u)) & 0xffffu;
			vec4 col; float cv = cmdcov(oC + id * 8u, p, col);
#ifdef OVL
			if (cv > 0.0) { c = mix(c, col.rgb * hk, cv * col.a); hit = true; }
#else
			if (cv > 0.0) c = mix(c, col.rgb, cv * col.a);
#endif
		}
		acc += c;
	}
	vec3 c = acc * 0.25;
#ifdef OVL
	if (!hit) return;
#ifdef OVLK
	{ ivec2 k = q - ivec2(x0, 0); if (k.x >= 0 && k.x < 1024 && k.y < 928) { uint i = uint((k.y >> 1) * 512 + (k.x >> 1)); atomicOr(cmk.m[1024u + (cmk.m[1010] & 1u) * 7424u + (i >> 5u)], 1u << (i & 31u)); } }
#endif
#ifdef OVLM
	imageStore(target, q, vec4(texelFetch(curt, q, 0).rgb, 1)); return;
#endif
#else
	if (ui.w[3] != 0u) c *= 0.58;   // HDR (PQ)
#endif
	imageStore(target, q, vec4(c, 1));
}
#else
'''
CM_OLD = ('\t\tcmk.e[1000u + 2u * v] = fl; cmk.e[1001u + 2u * v] = ui.w[4];\n'
          '\t\t// Panel box: the fixed side menu, or the HUD card\n'
          '\t\tcmk.e[1012u + 2u * v] = mn ? (2570u | (340u << 16u)) : ui.w[1]; cmk.e[1013u + 2u * v] = mn ? (3770u | (1804u << 16u)) : ui.w[9];\n')
CM_NEW = ('#if OUT_W == 3840\n' + CM_OLD + '#else   // (TEST94) smaller output: the UI words are 4K pixels; EXT gets output pixels (origin and box, far corner rounded up)\n'
          '\t\tcmk.e[1000u + 2u * v] = fl; cmk.e[1001u + 2u * v] = ui.w[4] * uint(OUT_W) / 3840u;\n'
          '\t\tuint b0 = ui.w[1], b1 = ui.w[9];\n'
          '\t\tb0 = ((b0 & 0xffffu) * uint(OUT_W) / 3840u) | (((b0 >> 16u) * uint(OUT_W) / 3840u) << 16u);\n'
          '\t\tb1 = (((b1 & 0xffffu) * uint(OUT_W) + 3839u) / 3840u) | ((((b1 >> 16u) * uint(OUT_W) + 3839u) / 3840u) << 16u);\n'
          '\t\tcmk.e[1012u + 2u * v] = mn ? (uint(2570 * OUT_W / 3840) | (uint(340 * OUT_W / 3840) << 16u)) : b0;\n'
          '\t\tcmk.e[1013u + 2u * v] = mn ? (uint(3770 * OUT_W / 3840) | (uint(1804 * OUT_W / 3840) << 16u)) : b1;\n#endif\n')
WP = lambda old, tail: (1, old, '#if (OUT_H % 16) == 0\n' + old + '\n#else   // (TEST94) the 1/16 weight map has a partial last row (1080p)\n'
                        + old.replace('(wpt, samp), uv,', '(wpt, samp), uv * vec2(1.0, float(OUT_H) / float(OQ16H * 16)),') + '\n#endif')
ED = {
 'shaders/vg_ovm2.comp': [
  (1, 'layout(local_size_x = 8, local_size_y = 8) in;\n#ifndef PASSO', 'layout(local_size_x = 8, local_size_y = 8) in;\n' + HDR + '#ifndef PASSO'),
  (1, 'if (q.x >= 480 || q.y >= 270) return;', 'if (q.x >= OQ8W || q.y >= OQ8H) return;'),
  (1, 'vec2 ts = vec2(3840.0, 2160.0);', 'vec2 ts = vec2(OUT_W, OUT_H);'),
  (1, 'ivec2 sz = ivec2(480, 270);', 'ivec2 sz = ivec2(OQ8W, OQ8H);'),
  (1, 'if (q.x >= 3840 || q.y >= 2160) return;', 'if (q.x >= OUT_W || q.y >= OUT_H) return;'),
  (1, '#endif\nvoid main() {\n#ifdef OVL   // counter', '#endif\n' + SMALL_MAIN + 'void main() {\n#ifdef OVL   // counter'),
  (1, '\timageStore(target, q, vec4(c, 1));\n}\n#endif', '\timageStore(target, q, vec4(c, 1));\n}\n#endif   // OUT_W\n#endif'),
 ],
 'shaders/hb2_cmclr.comp': [
  (1, 'layout(local_size_x = 8, local_size_y = 8) in;', 'layout(local_size_x = 8, local_size_y = 8) in;\n#ifndef OUT_W   // (TEST94) output size (4K default = today\'s code)\n#define OUT_W 3840\n#define OUT_H 2160\n#endif'),
  (1, CM_OLD, CM_NEW)],
 'shaders/vg_sync_lap.comp': [WP('\t\tfloat wp = textureLod(sampler2D(wpt, samp), uv, 0.0).r;', '')],
 'final/lap2.comp': [WP('\t\tvec4 wq = textureLod(sampler2D(wpt, samp), uv, 0.0); float wp = wq.r, wb = bw > 0.0 ? wq.a * bw : 0.0;', '')],
}
bad = 0
for p, L in ED.items():
    s = open(p, encoding='utf-8', newline='').read(); nl = '\r\n' if '\r\n' in s else '\n'; ok = 1
    if nl == '\r\n': s = s.replace('\r\n', '\n')
    for n, old, new in L:
        c = s.count(old)
        if c != n: print('CONTAGEM', p, repr(old[:70]), c, 'esperado', n); ok = 0; bad = 1; continue
        s = s.replace(old, new)
    if ok: open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', nl)); print('ok', p, len(L))
sys.exit(bad)
