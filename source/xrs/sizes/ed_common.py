"""(TEST94) helper used once: the regular output-size idioms of the XRS shaders -> the macros of shaders/lpz_out.glsl.
Only code is touched (the part of each line before '//'). Prints what is left for hand editing."""
import re, sys, glob, os
R = [
 (r'ivec2\(3839, 2159\)', 'ivec2(OUT_W - 1, OUT_H - 1)'), (r'ivec2\(959, 539\)', 'ivec2(OQ4W - 1, OQ4H - 1)'),
 (r'ivec2\(479, 269\)', 'ivec2(OQ8W - 1, OQ8H - 1)'), (r'ivec2\(239, 134\)', 'ivec2(OQ16W - 1, OQ16H - 1)'),
 (r'ivec2\(119, 67\)', 'ivec2(OQ32W - 1, OQ32H - 1)'),
 (r'vec2\(3840\.0, 2160\.0\)', 'vec2(OUT_W, OUT_H)'), (r'(?<!i)vec2\(960\.0, 540\.0\)', 'vec2(OQ4W, OQ4H)'),
 (r'(?<!i)vec2\(480\.0, 270\.0\)', 'vec2(OQ8W, OQ8H)'), (r'(?<!i)vec2\(240\.0, 135\.0\)', 'vec2(OQ16W, OQ16H)'),
 (r'ivec2\(3840, 2160\)', 'ivec2(OUT_W, OUT_H)'), (r'ivec2\(960, 540\)', 'ivec2(OQ4W, OQ4H)'), (r'ivec2\(480, 270\)', 'ivec2(OQ8W, OQ8H)'),
 (r'(\w+\.x >= )3840( \+ min\(pc\.EW, 0\))? \|\| (\w+\.y >= )2160\b', r'\1OUT_W\2 || \3OUT_H'),
 (r'(\w+\.x >= )960( \+ min\(pc\.EW, 0\))? \|\| (\w+\.y >= )540\b', r'\1OQ4W\2 || \3OQ4H'),
 (r'(\w+\.x >= )480( \+ min\(pc\.EW, 0\))? \|\| (\w+\.y >= )270\b', r'\1OQ8W\2 || \3OQ8H'),
 (r'(\w+\.x >= )240( \+ min\(pc\.EW, 0\))? \|\| (\w+\.y >= )135\b', r'\1OQ16W\2 || \3OQ16H'),
 (r'(\w+\.x >= )3840( \+ min\(pc\.EW, 0\))\)', r'\1OUT_W\2)'),
 (r'(\w+\.x < )3840\.0( && \w+\.y < )2160\.0', r'\1float(OUT_W)\2float(OUT_H)'),
 (r'\+ 0\.5 - 480\.0\) / f', '+ 0.5 - float(OQ4W / 2)) / f'), (r'\+ 0\.5 - 270\.0\) / f', '+ 0.5 - float(OQ4H / 2)) / f'),
 (r'\(960\.0 / float\(pc\.EW\)\)', '(float(OQ4W) / float(pc.EW))'), (r'= 3840\.0 / float\(pc\.EW\)', '= float(OUT_W) / float(pc.EW)'),
]
LEFT = re.compile(r'(?<![0-9.a-zA-Z_])(3840|2160|1920|1080|960|540|480|270|240|135|120|68|67|3839|2159|959|539|479|269|239|134|119)(\.0)?(?![0-9a-zA-Z_.])')
for p in sys.argv[1:]:
    s = open(p, encoding='utf-8', newline='').read(); out = []; n = 0
    for i, l in enumerate(s.split('\n')):
        c, sep, cm = l.partition('//')
        for a, b in R:
            c, k = re.subn(a, b, c); n += k
        out.append(c + sep + cm)
        if LEFT.search(c) and '#define O' not in c: print('%s:%d: %s' % (os.path.basename(p), i + 1, c.strip()[:230]))
    open(p, 'w', encoding='utf-8', newline='').write('\n'.join(out))
    print('--', os.path.basename(p), n, 'trocas')
