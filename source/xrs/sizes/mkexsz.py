"""(RC2) XRS at other output sizes: writes lsfg/lsfg_pipe_ex1440.h / _1080.h and lsfg/final_k_1440.h / _1080.h from the approved
4K tables (lsfg/lsfg_pipe_ex.h, lsfg/final_k.h), in the style of gath_fix/48/p48.py (swap only the code, shift the kernels and the
HIPATCH). The 4K pipe cannot be regenerated (its generator chain is gath_fix/48/mklsfg.44.py + p48.py + later swaps), so the
passes, bindings, order, memory offsets and allocation sizes stay as they are; only these change per size:
  - the code of every kernel of kern.py (compiled by build.sh with -DOUT_W/-DOUT_H; same sources, 4K defaults = today's code),
  - w/h of the output-relative images (1/4, 1/8, 1/16 grids, the FSR optical-flow pyramid, the menu blur rows),
  - the dispatch of the output-relative passes, the FSR constant blocks (EX_CONSTS +0x800) and flow_w/h (log only).
Images keep their 4K offset and allocation size (they only shrink): the 94 MiB layout is the same at every size.
usage: python -I mkexsz.py DIR4K DIR1440 DIR1080      (DIRs = build.sh outputs; DIR4K must reproduce the 4K tables exactly)
Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later"""
import os, re, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import kern
L = os.path.join(HERE, '..', '..', 'lsfg')
cd = lambda a, b: (a + b - 1) // b

W64 = {}
def kinfo(D, sid):   # same path as mkfinal.py / p48.py (RADV disassembly with bytes)
    d = open(os.path.join(D, sid + '.cache'), 'rb').read(); txt = open(os.path.join(D, sid + '.txt')).read()
    assert 'Shader disassembly is not supported' not in txt
    code = open(os.path.join(D, sid + '.bin'), 'rb').read(); i = d.find(code[:32]); assert i > 0, sid
    base = i - 1320
    w = lambda o: struct.unpack_from('<I', d, o + base)[0]
    dis = txt.split('disasm:', 1)[1]
    assert 'scratch_load' not in dis and 'scratch_store' not in dis, (sid, 'scratch')
    W64[(D, sid)] = 'uses_wide_subgroup_intrinsics: true' in txt or bool(re.search(r'_b64 exec|exec, |saveexec_b64', dis))   # compared with the 4K build
    r1, r2 = w(0xcc), w(0xd0); assert not (r2 & 1), (sid, 'scratch_en')
    n0 = 1 + sum(len(mm.group(1).split()) for mm in (re.search(r';\s*([0-9a-f]{8}(?:\s+[0-9a-f]{8})*)\s*$', l) for l in dis.split('s_endpgm')[0].splitlines()[:-1]) if mm)
    rep = n0 * 4 != len(code); idx = 0; hits = []; lastw = 0
    for line in dis.splitlines():
        mm = re.search(r';\s*([0-9a-f]{8}(?:\s+[0-9a-f]{8})*)\s*$', line)
        if not mm:
            rp = re.search(r'\(then repeated (\d+) times\)', line)
            if rp and rep: idx += lastw * int(rp.group(1))
            continue
        lastw = len(mm.group(1).split())
        if re.search(r's_movk_i32 s\d+, 0x8000(?![0-9a-fx])', line):
            assert (int(mm.group(1).split()[0], 16) & 0xff80ffff) == 0xb0008000; hits.append(idx)
        idx += len(mm.group(1).split())
        if 's_endpgm' in line: break
    assert idx * 4 == len(code), (sid, idx * 4, len(code))
    return code, r1, r2, hits

vgpr = lambda r1: ((r1 & 63) + 1) * 8

# ---------------------------------------------------------------- the 4K pipe
H = open(os.path.join(L, 'lsfg_pipe_ex.h'), encoding='utf-8').read()
mk = re.search(r'static const struct lp_kernel EX_KERNELS\[\] = \{\n(.*?)\n\};', H, re.S)
K = []
for l in mk.group(1).split('\n'):
    q = re.match(r'\s*\{([^}]*)\}, /\* (\S+) \*/', l); K.append(([int(x, 0) for x in q.group(1).split(',')], q.group(2)))
KN = [n for _, n in K]
mi = re.search(r'static const struct lp_image EX_IMAGES\[\] = \{\n(.*?)\n\};', H, re.S)
IM = [[int(x, 0) for x in re.match(r'\s*\{([^}]*)\},?', l).group(1).split(',')] for l in mi.group(1).split('\n')]
mp = re.search(r'static const struct lp_pass EX_PASSES\[\] = \{\n(.*?)\n\};', H, re.S)
PL = mp.group(1).split('\n'); PRE = re.compile(r'^(\s*\{)(\d+), (\d+), (\d+), (\d+), (\d+), (\d+), (.*)$')
PS = [PRE.match(l) for l in PL]; assert all(PS)
mh = re.search(r'static const uint32_t EX_HIPATCH\[(\d+)\] = \{([^}]*)\};', H); HIP = [int(x) for x in mh.group(2).split(',')]
mc = re.search(r'static const unsigned char EX_CONSTS\[(\d+)\] = \{([^}]*)\};', H); CONSTS = bytes(int(x) for x in mc.group(2).split(','))
mcode = re.search(r'static const unsigned char EX_CODE\[(\d+)\] = \{([^}]*)\};', H); CODE = bytes(int(x) for x in mcode.group(2).split(','))
ms = re.search(r'static const struct lp_pipe EX = \{\n(.*?)\n\};', H, re.S); SL = ms.group(1).split('\n')
assert len(K) == 68 and len(IM) == 79 and len(PS) == 79 and len(CODE) == int(mcode.group(1)) and len(CONSTS) == 4352

# images by role (their 4K size is checked: a changed pipe stops the tool instead of guessing)
Q4 = {24: (960, 540), 25: (960, 540), 59: (960, 540), 60: (960, 540), 64: (960, 540), 65: (960, 540), 66: (960, 540)}
Q8 = {67: (480, 270), 71: (480, 270)}
Q16 = {i: (240, 135) for i in (12, 13, 22, 26, 68, 69, 70, 72, 73)}
OV8H = {77: (512, 270), 78: (512, 270)}   # hb2_ovm2 blur rows: sampled by row / image height (vg_ovm2.comp), width read back by textureSize
LUMA = list(range(27, 34)) + list(range(34, 41)); FLOW = list(range(41, 55)); OFV = 55
for d in (Q4, Q8, Q16, OV8H):
    for i, wh in d.items(): assert tuple(IM[i][2:4]) == wh, (i, IM[i])
# passes by kernel: OUT = output grid (u px per group, u = 3840 / gx), PROP = proportional, MENU = the old side panel, FSR, the rest kept
OUT = {'vg_sync_rsv', 'vg_sync_hudm', 'vg_sync_hudd', 'vg_sync_gdec', 'vg_sync_decb', 'vg_sync_gmont', 'vg_sync_mbl', 'vg_sync_lens',
       'vg_sync_rl4', 'vg_sync_rlm', 'vg_sync_rl8', 'vg_sync_rmn', 'vg_sync_lwa', 'vg_sync_lwb', 'vg_sync_lap', 'rg_mov', 'rg_msk',
       'rg_comp', 'rg_fshz', 'rg_fsh', 'rg_solz', 'rg_sol', 'hb2_ovm2_dg', 'hb2_ovm2_p0', 'hb2_ovm2_h', 'hb2_ovm2_v', 'hb2_ovm2_d'}
PROP = {'hb2_ovm2_o', 'hb2_ovm2_ok'}
FSRK = {'fsr_of_prepare_luma4', 'fsr_of_luminance_pyramid', 'fsr_of_search', 'fsr_of_filter', 'fsr_of_scale'}
KEEP = {'vg_clear', 'vg_ext', 'reccol', 'rawmvh', 'rawdph', 'boxcopy', 'vg_sync_savedh', 'vg_sync_gate', 'vg_sync_mmc', 'vg_sync_mmap',
        'vg_sync_pan', 'lpz_clear', 'rg_cam', 'rg_lab', 'overlay', 'hb2_cmflip', 'hb2_cmclr'}   # game-texture grids, fixed grids, 1x1

def fsr(OW, OH):   # gath_fix f3_pipe.of_only(quarter=True) at output/4 (FidelityFX SDK optical flow, MIT; used by the 4K pipe already)
    KOF, BLK = 7, 8
    grp = lambda s, t: (max(1, s) + t - 1) // t
    luma = [(max(1, OW >> l), max(1, OH >> l)) for l in range(KOF)]
    fw = [grp(OW, BLK)]; fh = [grp(OH, BLK)]
    for l in range(1, KOF): fw.append((fw[-1] + 1) // 2); fh.append((fh[-1] + 1) // 2)
    spd = lambda w, h, f: ((max(1, w) - 1) // 64 + 1, (max(1, h) - 1) // 64 + 1, f)
    lgx, lgy, lm = spd(OW, OH, 4)
    blobs = [struct.pack('<2iIIiI2f', OW, OH, max(0, s - 1), KOF, 100, 0, 0.0, 1.0) for s in range(KOF + 1)]
    blobs.append(struct.pack('<II2II3I', lm, lgx * lgy, 0, 0, lgx * lgy, 0, 0, 0))
    blobs = [b + b'\0' * (256 - len(b)) for b in blobs]
    disp = {'prep': (grp(grp(OW, 2), 16), grp(grp(OH, 2), 16)), 'pyr': (lgx, lgy)}
    for l in range(KOF):
        disp[('search', l)] = ((grp(max(1, OW >> l), 4) * 16 + 63) // 64, grp(max(1, OH >> l), 16))
        disp[('filter', l)] = (grp(fw[l], 16), grp(fh[l], 4))
        if l > 0: disp[('scale', l)] = (grp(fw[l - 1], 4), grp(fh[l - 1], 4))
    return luma, list(zip(fw, fh)), blobs, disp

def build(OW, OH, D, tag):
    S = OW / 3840.0; Q4W, Q4H, Q8W, Q8H = OW // 4, OH // 4, OW // 8, OH // 8; Q16W, Q16H = OW // 16, cd(OH, 16)
    # ---- images
    im = [list(x) for x in IM]
    for i in Q4: im[i][2:4] = [Q4W, Q4H]
    for i in Q8: im[i][2:4] = [Q8W, Q8H]
    for i in Q16: im[i][2:4] = [Q16W, Q16H]
    for i in OV8H: im[i][3] = Q8H
    luma, flow, blobs, disp = fsr(Q4W, Q4H)
    for j, i in enumerate(LUMA): im[i][2:4] = list(luma[j % 7])
    for j, i in enumerate(FLOW): im[i][2:4] = list(flow[j % 7])
    im[OFV][2:4] = list(flow[0])
    for a, b in zip(im, IM): assert a[2] <= b[2] and a[3] <= b[3] and a[0] == b[0] and a[1] == b[1], (a, b)   # only shrink
    # ---- passes (k, mode, nbind, cap, bindings and push stay; only gx, gy)
    pl = []
    for m in PS:
        k, gx, gy = int(m.group(2)), int(m.group(6)), int(m.group(7)); n = KN[k]
        refs = [int(x) for x in re.search(r'\{([-\d,]+)\}', m.group(8)).group(1).split(',')]
        if n in OUT:
            u = 3840 // gx; assert u * gx == 3840 and gy == cd(2160, u), (n, gx, gy); nx, ny = cd(OW, u), cd(OH, u)
        elif n in PROP: nx, ny = cd(gx * OW, 3840), cd(gy * OH, 2160)
        elif n == 'ovmenu': assert (gx, gy) == (150, 183); nx, ny = cd(1200 * OW // 3840, 8), cd(1464 * OW // 3840, 8)   # mklsfg.py MNW_/MNH_
        elif n == 'fsr_of_prepare_luma4': nx, ny = disp['prep']
        elif n == 'fsr_of_luminance_pyramid': nx, ny = disp['pyr']
        elif n in ('fsr_of_search', 'fsr_of_filter', 'fsr_of_scale'): l = -1001 - [r for r in refs if r <= -1000][0]; nx, ny = disp[(n[7:], l)]
        else: assert n in KEEP, n; nx, ny = gx, gy
        pl.append('%s%s, %s, %s, %s, %d, %d, %s' % (m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), nx, ny, m.group(8)))
    return im, pl, blobs

# (RC8) kernels of the flow chain (left out of the LEVE mid list, EX_SK): at 1440/1080 the injector never builds the full mid
# list (flow keys refused at the smaller outputs), so their code is a bare s_endpgm there. Frees ~50 KB of the code area for
# the RC8 native features (the area ends at the 0x60000 mark).
STUB = {'fsr_of_prepare_luma4', 'fsr_of_luminance_pyramid', 'fsr_of_search', 'fsr_of_filter', 'fsr_of_scale', 'rg_fshz', 'rg_fsh', 'rg_solz', 'rg_sol'}
def code_for(D, base_check=False):
    names = {r[0] for r in kern.EXK}
    code = b''; hip = []; rows = []; info = {}
    for i, (v, n) in enumerate(K):
        a = v[0]; b = K[i + 1][0][0] if i + 1 < len(K) else len(CODE); slot = b - a
        old_hip = [h - a // 4 for h in HIP if a // 4 <= h < b // 4]
        v2 = list(v); off = len(code); v2[0] = off
        if n in names:
            c, r1, r2, hits = kinfo(D, n); info[n] = (len(c), r1, r2)
            if n in STUB: c, hits = struct.pack('<I', 0xBF810000), []   # (RC8) s_endpgm: never run at this size; (RC20) at 4K too (stub4k.py)
            assert (r2 >> 1) & 31 == (v[2] >> 1) & 31, (n, 'user sgprs')   # same bindings/push -> same user SGPRs (the tables do not change)
            assert vgpr(r1) <= max(64, vgpr(v[1])), (n, 'vgpr', vgpr(r1), vgpr(v[1]))
            new = c + b'\0' * ((slot if len(c) <= slot and not (not base_check and n in STUB) else cd(len(c), 256) * 256) - len(c))
            if n in STUB: new = c + b'\0' * 252   # (RC20) one 256-byte slot at every size
            v2[1], v2[2] = r1, r2; hip += [off // 4 + j for j in hits]
            assert W64[(D, n)] == W64.get((D4, n), W64[(D, n)]), (n, 'wave64 flag differs from the 4K build')
            if base_check: assert new == CODE[a:b] and hits == old_hip and (r1, r2) == (v[1], v[2]), (n, 'differs from the 4K tables')
        else:
            new = CODE[a:b]; hip += [off // 4 + j for j in old_hip]
        code += new; rows.append((v2, n))
    return code, sorted(hip), rows, info

def write(OW, OH, D, tag, dst):
    im, pl, blobs = build(OW, OH, D, tag)
    code, hip, rows, info = code_for(D, base_check=(OW == 3840))
    consts = CONSTS[:0x800] + b''.join(blobs); assert len(consts) == len(CONSTS)
    if OW == 3840:   # self-test: the 4K run must give the approved tables back, byte for byte
        assert consts == CONSTS, 'FSR constants differ'
        assert code == CODE and hip == HIP, 'code/hipatch differ'
        assert pl == PL and [list(x) for x in IM] == im, 'passes/images differ'
        return None
    mark = int(SL[2].split(',')[1], 16); assert len(code) <= mark, ('code runs into the marks', len(code), hex(mark))
    N = 'EX%d' % OH
    sl = list(SL)
    sl[0] = '  %s_KERNELS, %s_IMAGES, %s_PASSES, %s_HIPATCH, %s_CONSTS, %s_CODE,' % ((N,) * 6)
    sl[1] = '  %d, %d, %d, %d, %d, %d,' % (len(rows), len(im), len(pl), len(hip), len(consts), len(code))
    f3 = SL[3].split(','); f3[0] = '  %d' % (OW // 2); f3[1] = ' %d' % (OH // 2); sl[3] = ','.join(f3)   # flow_w/h: only logged
    o = ['/* Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later */',
         '/* XRS pipeline tables for a %dx%d output (RC2): the 4K tables (lsfg_pipe_ex.h) with the code compiled for this size and the' % (OW, OH),
         ' * output-relative images/dispatches scaled (xrs/sizes/mkexsz.py). Same passes, bindings, offsets and 94 MiB layout. Generated - do not edit.',
         ' * Include after lsfg_pipe_ex.h (EX_KW / EX_SK are shared). */',
         '#pragma once', '#include <stdint.h>', '#include "lsfg_types.h"',
         'static const struct lp_kernel %s_KERNELS[] = {' % N]
    o += ['  {%#x, %#x, %#x, %d, %d, %d, %d, %d, %d}, /* %s */' % (tuple(v) + (n,)) for v, n in rows] + ['};']
    o += ['static const struct lp_image %s_IMAGES[] = {' % N] + ['  {%#x, %#x, %d, %d, %d, %d},' % tuple(x) for x in im] + ['};']
    o += ['static const struct lp_pass %s_PASSES[] = {' % N] + pl + ['};']
    o += ['static const uint32_t %s_HIPATCH[%d] = {%s};' % (N, len(hip), ','.join(map(str, hip)))]
    o += ['static const unsigned char %s_CONSTS[%d] = {%s};' % (N, len(consts), ','.join(map(str, consts)))]
    o += ['static const unsigned char %s_CODE[%d] = {%s};' % (N, len(code), ','.join(map(str, code)))]
    o += ['static const struct lp_pipe %s = {' % N] + sl + ['};', '']
    open(dst, 'w', encoding='utf-8', newline='\n').write('\n'.join(o))
    big = [(n, vgpr(r1)) for n, (ln, r1, r2) in info.items() if vgpr(r1) > 64]
    print('%s: code %d (mark %#x), hipatch %d, kernels over 64 VGPR (allowed: same as 4K): %s' % (os.path.basename(dst), len(code), mark, len(hip), big))
    return code

def write_fn(D, dst, OH):
    FH = open(os.path.join(L, 'final_k.h'), encoding='utf-8').read()
    rows0 = re.findall(r'\n  \{(0x[0-9a-f]+), (0x[0-9a-f]+), (0x[0-9a-f]+), (\d+), (\d+), 1, (\d+), 0, 0\}, /\* (\w+) \(\d+ bytes\) \*/', FH)
    assert [r[6] for r in rows0] == [n for n, *_ in kern.FNK]
    code = b''; rows = []; hip = []
    for off0, r10, r20, lx, ly, np_, n in rows0:
        c, r1, r2, hits = kinfo(D, n)
        assert not W64[(D, n)], (n, 'wave64')
        assert (r2 >> 1) & 31 == (int(r20, 16) >> 1) & 31 and ((r2 >> 15) & 0x1ff) * 512 <= 32768 and vgpr(r1) <= max(64, vgpr(int(r10, 16))), (n, hex(r1), hex(r2))
        off = len(code); hip += [off // 4 + j for j in hits]; code += c + b'\0' * (-len(c) % 256)
        rows.append('  {%#x, %#x, %#x, %s, %s, 1, %s, 0, 0}, /* %s (%d bytes) */' % (off, r1, r2, lx, ly, np_, n, len(c)))
    P = 'FN%d' % OH
    s = ['/* Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later */',
         '/* XRS kernels "2" compiled for a %dp output (RC2, xrs/sizes/mkexsz.py; same sources and order as final_k.h). Generated - do not edit. */' % OH,
         '#pragma once', '#include "lsfg_types.h"',
         'static const struct lp_kernel %s_KERNELS[FN_NK] = {' % P, *rows, '};',
         'static const uint32_t %s_HIPATCH[%d] = {%s};' % (P, max(len(hip), 1), ','.join(map(str, hip)) or '0'),
         '#define %s_NHIPATCH %d' % (P, len(hip)),
         'static const unsigned char %s_CODE[%d] = {%s};' % (P, len(code), ','.join(map(str, code))), '']
    open(dst, 'w', encoding='utf-8', newline='\n').write('\n'.join(s))
    print('%s: %d bytes, %d hipatch, XC3 end %#x (tables at 0x140000)' % (os.path.basename(dst), len(code), len(hip), 0x128000 + len(code)))
    assert 0x128000 + len(code) <= 0x140000

if __name__ == '__main__':
    d4, d14, d10 = sys.argv[1:4]; D4 = d4
    write(3840, 2160, d4, '4k', None); print('4K self-test: tables reproduced byte for byte')
    write(2560, 1440, d14, '1440', os.path.join(L, 'lsfg_pipe_ex1440.h'))
    write(1920, 1080, d10, '1080', os.path.join(L, 'lsfg_pipe_ex1080.h'))
    write_fn(d14, os.path.join(L, 'final_k_1440.h'), 1440)
    write_fn(d10, os.path.join(L, 'final_k_1080.h'), 1080)
