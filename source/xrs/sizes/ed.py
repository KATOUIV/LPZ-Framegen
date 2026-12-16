"""(TEST94) helper used once to put the output-size macros into the shaders: exact replacements, each with its expected count.
usage: python -I ed.py file < list   (lines: count@@old@@new ; '#' starts a comment line; \\n in 'new' = line break)"""
import sys
p = sys.argv[1]; s = open(p, encoding='utf-8', newline='').read(); bad = 0; nl = '\r\n' if '\r\n' in s else '\n'
for l in sys.stdin.read().split('\n'):
    if not l.strip() or l.startswith('#'): continue
    n, old, new = l.rstrip('\r').split('@@')
    c = s.count(old)
    if c != int(n): print('CONTAGEM', p, repr(old), c, 'esperado', n); bad = 1; continue
    s = s.replace(old, new.replace('\\n', nl))
if not bad: open(p, 'w', encoding='utf-8', newline='').write(s)
sys.exit(bad)
