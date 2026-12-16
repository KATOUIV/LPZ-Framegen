"""(RC18) swaps the code of some EX kernels in the 4K tables (lsfg/lsfg_pipe_ex.h) in place, in the style of mkexsz.py: every other
kernel of kern.py compiled in DIR4K must still give the approved bytes (toolchain check), the swapped ones keep their slot when they
fit (else the following kernels shift by whole 256-byte blocks), user SGPRs must match, VGPR within the 4K limit, the code stays
under the mark area; HIPATCH recomputed from the s_movk 0x8000 of each kernel. Afterwards run mkexsz.py for 1440/1080.
usage: python -I swap4k.py DIR4K name [name ...]
Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later"""
import os, re, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import kern, mkexsz as M
D4, names = sys.argv[1], set(sys.argv[2:])
M.D4 = D4
EXK = {r[0] for r in kern.EXK}; assert names <= EXK, names - EXK
code = b''; hip = []; rows = []
for i, (v, n) in enumerate(M.K):
    a = v[0]; b = M.K[i + 1][0][0] if i + 1 < len(M.K) else len(M.CODE); slot = b - a
    old_hip = [h - a // 4 for h in M.HIP if a // 4 <= h < b // 4]
    v2 = list(v); off = len(code); v2[0] = off
    if n in EXK:
        c, r1, r2, hits = M.kinfo(D4, n)
        if n not in names and n not in M.STUB:   # toolchain check: same bytes as the approved tables ((RC20) the flow chain is a stub)
            assert c + b'\0' * (slot - len(c)) == M.CODE[a:b] and hits == old_hip and (r1, r2) == (v[1], v[2]), (n, 'differs from the 4K tables')
    if n in names:
        assert (r2 >> 1) & 31 == (v[2] >> 1) & 31, (n, 'user sgprs')
        assert M.vgpr(r1) <= max(64, M.vgpr(v[1])), (n, 'vgpr', M.vgpr(r1), M.vgpr(v[1]))
        assert not (r2 & 1), (n, 'scratch')
        new = c + b'\0' * ((slot if len(c) <= slot else M.cd(len(c), 256) * 256) - len(c))
        v2[1], v2[2] = r1, r2; hip += [off // 4 + j for j in hits]
        print('%s: %d bytes (slot %d), vgpr %d (was %d), rsrc %#x/%#x (was %#x/%#x)' % (n, len(c), slot, M.vgpr(r1), M.vgpr(v[1]), r1, r2, v[1], v[2]))
    else:
        new = M.CODE[a:b]; hip += [off // 4 + j for j in old_hip]
    code += new; rows.append((v2, n))
mark = int(M.SL[2].split(',')[1], 16); assert len(code) <= mark, ('code runs into the marks', len(code), hex(mark))
hip.sort()
H = M.H
kr = '\n'.join('  {%#x, %#x, %#x, %d, %d, %d, %d, %d, %d}, /* %s */' % (tuple(v) + (n,)) for v, n in rows)
old_k = M.mk.group(1)
# keep the original row formatting where nothing changed
ol = old_k.split('\n'); nl = kr.split('\n')
for j, (v, n) in enumerate(rows):
    if v == M.K[j][0]: nl[j] = ol[j]
H = H.replace(old_k, '\n'.join(nl), 1)
H = H.replace(M.mh.group(0), 'static const uint32_t EX_HIPATCH[%d] = {%s};' % (len(hip), ','.join(map(str, hip))), 1)
H = H.replace(M.mcode.group(0), 'static const unsigned char EX_CODE[%d] = {%s};' % (len(code), ','.join(map(str, code))), 1)
sl1 = M.SL[1]; f = sl1.split(',');
nums = [x.strip() for x in f if x.strip()]
assert int(nums[3]) == len(M.HIP) and int(nums[5]) == len(M.CODE), sl1
nums[3] = str(len(hip)); nums[5] = str(len(code))
new_sl1 = '  ' + ', '.join(nums) + ','
H = H.replace('\n' + sl1 + '\n', '\n' + new_sl1 + '\n', 1)
open(os.path.join(M.L, 'lsfg_pipe_ex.h'), 'w', encoding='utf-8', newline='\n').write(H)
print('lsfg_pipe_ex.h: code %d (was %d, mark %#x), hipatch %d (was %d)' % (len(code), len(M.CODE), mark, len(hip), len(M.HIP)))
