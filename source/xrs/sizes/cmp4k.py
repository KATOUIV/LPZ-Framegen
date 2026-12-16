"""(TEST94) proof: the code compiled from the sources (4K defaults) against the code inside lsfg_pipe_ex.h / final_k.h.
usage: python -I cmp4k.py DIR_FROM_build.sh"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kern
L = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lsfg'); D = sys.argv[1]
def load(path, pre, code):
    H = open(path, encoding='utf-8').read()
    ks = [(int(m.group(1), 16), m.group(2).split()[0]) for m in re.finditer(r'\n  \{(0x[0-9a-f]+|0), [^}]*\}, /\* (.*?) \*/', H.rsplit(code, 1)[0])]
    c = bytes(int(x) for x in re.search(code + r'\[\d+\] = \{([^}]*)\}', H).group(1).split(','))
    return ks, c
bad = 0
for path, code, rows in ((os.path.join(L, 'lsfg_pipe_ex.h'), 'EX_CODE', [r[0] for r in kern.EXK]), (os.path.join(L, 'final_k.h'), 'FN_CODE', [r[0] for r in kern.FNK])):
    ks, c = load(path, '', code); offs = sorted(o for o, _ in ks) + [len(c)]
    for n in rows:
        o = next((o for o, nn in ks if nn == n), None)
        if o is None: bad += 1; print("SEM KERNEL", n); continue
        e = offs[offs.index(o) + 1]
        b = open(os.path.join(D, n + '.bin'), 'rb').read()
        same = c[o:o + len(b)] == b and not any(c[o + len(b):e])
        if not same: bad += 1; print('DIFERENTE', n, 'novo', len(b), 'vaga', e - o)
print('kernels', len(kern.EXK) + len(kern.FNK), 'diferentes', bad)
