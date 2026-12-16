"""(TEST94) helper used once: hand edits that put the output-size macros into the combo gmont and the kernels "2".
Each edit = (expected count, old, new). Run from xrs/: python -I sizes/ed2.py"""
import sys
MENU = ('o.x >= 2570 && o.x < 2570 + 1200 && o.y >= 340 && o.y < 340 + 1464',
        'o.x >= OPX(2570) && o.x < OPX(2570) + OPX(1200) && o.y >= OPX(340) && o.y < OPX(340) + OPX(1464)')
MM = ('o.x >= 84 && o.x < 648 && o.y >= 1772 && o.y < 2078', 'o.x >= OPX(84) && o.x < OPX(648) && o.y >= OPX(1772) && o.y < OPX(2078)')
ED = {
 'combo/vg_sync_gmont.comp': [
  (1,) + MENU, (2, 'vec2(1920.0, 1080.0)', 'vec2(OUT_W / 2, OUT_H / 2)'), (1,) + MM,
  (2, 'vec2(366.0, 1925.0)', '(0.5 * vec2(OPX(84) + OPX(648), OPX(1772) + OPX(2078)))'),
  (1, 'LDA(bi.y * 960 + bi.x)', 'LDA(bi.y * OQ4W + bi.x)'), (3, 'LDB(bi.y * 960 + bi.x)', 'LDB(bi.y * OQ4W + bi.x)')],
 'final/gdec2.comp': [(1, 'da.v[bi.y * 960 + bi.x]', 'da.v[bi.y * OQ4W + bi.x]'), (1, 'db.v[bi.y * 960 + bi.x]', 'db.v[bi.y * OQ4W + bi.x]')],
 'final/lap2.comp': [
  (1, 'float db = h.x < 0.0 ? 3839.0 - pb.x : pb.x;', 'float db = h.x < 0.0 ? float(OUT_W - 1) - pb.x : pb.x;'),
  (1, '(qa.x >= 52.0 && qa.x < 680.0 && qa.y >= 1740.0 && qa.y < 2110.0)', '(qa.x >= float(OPX(52)) && qa.x < float(OPX(680)) && qa.y >= float(OPX(1740)) && qa.y < float(OPX(2110)))'),
  (1, '(pb.x >= 52.0 && pb.x < 680.0 && pb.y >= 1740.0 && pb.y < 2110.0)', '(pb.x >= float(OPX(52)) && pb.x < float(OPX(680)) && pb.y >= float(OPX(1740)) && pb.y < float(OPX(2110)))'),
  (1,) + MENU, (1,) + MM,
  (1, '(oa.x >= 84 && oa.x < 648 && oa.y >= 1772 && oa.y < 2078) || (ob2.x >= 84 && ob2.x < 648 && ob2.y >= 1772 && ob2.y < 2078)',
      '(oa.x >= OPX(84) && oa.x < OPX(648) && oa.y >= OPX(1772) && oa.y < OPX(2078)) || (ob2.x >= OPX(84) && ob2.x < OPX(648) && ob2.y >= OPX(1772) && ob2.y < OPX(2078))')],
 'final/mbl2.glsl': [(1,) + MENU],
 'final/lwb2.comp': [(1, 'q.x < 240 && q.y < 135;', 'q.x < OQ16W && q.y < OQ16H;')],
 'final/cam2.comp': [
  (1, 'layout(push_constant) uniform Params { int EW, EH; } pc;',
      'layout(push_constant) uniform Params { int EW, EH; } pc;\n// (TEST94) output size: same macros as ../shaders/lpz_out.glsl (this file has no includes)\n#ifndef OUT_W\n#define OUT_W 3840\n#define OUT_H 2160\n#endif\n#define OQ16W (OUT_W / 16)\n#define OQ16H ((OUT_H + 15) / 16)\n#define OPX(x) ((x) * OUT_W / 3840)'),
  (1, 'const int QW = 960, QH = 540, NPT = 96 * 54;',
      'const int QW = OUT_W / 4, QH = OUT_H / 4, NPT = 96 * 54;\n#if OUT_W == 3840\n#define PTQ(i) ivec2(((i) % 96) * 10, ((i) / 96) * 10)\n#else\n#define PTQ(i) ivec2(((i) % 96) * QW / 96, ((i) / 96) * QH / 54)\n#endif'),
  (1, 'ivec2 q = ivec2((i % 96) * 10, (i / 96) * 10);', 'ivec2 q = PTQ(i);'),
  (1, '!(q.x >= 20 && q.x < 940 && q.y >= 20 && q.y < 520)', '!(q.x >= OPX(20) && q.x < QW - OPX(20) && q.y >= OPX(20) && q.y < QH - OPX(20))'),
  (1, 'float f = 480.0 / tan(', 'float f = float(QW / 2) / tan(')],
}
bad = 0
for p, L in ED.items():
    s = open(p, encoding='utf-8', newline='').read(); nl = '\r\n' if '\r\n' in s else '\n'; ok = 1
    for n, old, new in L:
        c = s.count(old)
        if c != n: print('CONTAGEM', p, repr(old[:60]), c, 'esperado', n); ok = 0; bad = 1; continue
        s = s.replace(old, new.replace('\n', nl))
    if ok: open(p, 'w', encoding='utf-8', newline='').write(s); print('ok', p, len(L))
sys.exit(bad)
