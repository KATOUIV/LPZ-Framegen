"""(LPZ 2.0 TEST81-LITE) Gera lsfg/lite_k.h com os kernels do XRS Lite (xrs/lite/lt_*.comp; spv.sh + ps5.sh) - copia do mkicon.py.
uso: python -I mklite.py"""
import os, re, struct
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, 'out')
DST = os.path.join(H, '..', '..', 'lsfg', 'lite_k.h')
# nome, push (dwords), grupo local x, y (a ordem = enum LTK_*)
G = lambda n: (32, 1) if n == 'lt_cj' else (16, 16) if n in ('cb_f1', 'cb_f2') else (8, 8)
# (TEST86-LITE) lt_clr + lt_nq -> lt_cn
KS = [(n, 2) + G(n) for n in ['lt_cn', 'lt_cj', 'lt_cq', 'lt_hm', 'lt_splat', 'lt_vec', 'lt_tile',
      'lt_jfa16', 'lt_jfa8', 'lt_jfa4', 'lt_jfa2', 'lt_jfa1', 'lt_lw', 'lt_fill', 'lt_comp']]
# (TEST86-LITE) lista "Lite + XRS" (lite_xrs 1): mascara do combo (mesmos binarios do combo_k.h, menos cb_in -DLT_NN e cb_a -DLITE_F),
# blocos (lt_tm), gdec do EX por blocos, w no DM (lt_dmw), EXT 103 de volta a 0 (lt_rst). Codigo em bloco proprio (lite2_k.h, MH_OFF_DBL_TABLES)
KS2 = [(n, 0 if n in ('cb_zh', 'cb_zm', 'cb_a_l', 'cb_f1', 'cb_f2') else 2) + G(n) for n in
       ['cb_in_n', 'cb_zh', 'cb_zm', 'cb_a_l', 'cb_f1', 'cb_f2', 'lt_tm', 'lt_gdec_tm', 'lt_dmw', 'lt_rst']]
DST2 = os.path.join(H, '..', '..', 'lsfg', 'lite2_k.h')

def kinfo(sid):   # o mesmo caminho do mklsfg/p75 (RADV com bytes no texto)
    d = open(os.path.join(OUT, sid + '.cache'), 'rb').read(); txt = open(os.path.join(OUT, sid + '.txt')).read()
    assert 'Shader disassembly is not supported' not in txt
    code = open(os.path.join(OUT, sid + '.bin'), 'rb').read(); i = d.find(code[:32]); assert i > 0
    base = i - 1320
    w = lambda o: struct.unpack_from('<I', d, o + base)[0]
    dis = txt.split('disasm:', 1)[1]
    assert 'scratch_load' not in dis and 'scratch_store' not in dis, sid
    # (TEST83-LITE) the injector dispatches every kernel as wave32 (CS_W32_EN): a wave64 kernel (subgroup ops) runs wrong
    assert 'uses_wide_subgroup_intrinsics: true' not in txt and ('exec_lo' in dis or sid == 'lt_rst') and not re.search(r'_b64 exec|exec, |saveexec_b64', dis), (sid, 'wave64')
    r1, r2 = w(0xcc), w(0xd0); assert not (r2 & 1)
    # (TEST84-LITE) stay inside what the console already ran: TEST83's lt_cam (512 threads, 57 KB of LDS) hung the GPU on the first
    # Lite list; the proven kernels go up to 1024 threads with 20 KB and 256 threads with 31 KB of LDS
    lds = ((r2 >> 15) & 0x1ff) * 512; assert lds <= 32768, (sid, 'LDS', lds)
    assert ((r1 >> 29) & 1) and (r2 >> 1) & 31 <= 7, (sid, 'rsrc', hex(r1), hex(r2))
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

def block(KS):
    code = b''; rows = []; hip = []
    for n, np_, lx, ly in KS:
        c, r1, r2, hits = kinfo(n)
        assert lx * ly <= 256, (n, 'threads')
        off = len(code); hip += [off // 4 + j for j in hits]
        code += c + b'\0' * (-len(c) % 256)
        rows.append('  {%#x, %#x, %#x, %d, %d, 1, %d, 0, 0}, /* %s (%d bytes) */' % (off, r1, r2, lx, ly, np_, n, len(c)))
    return code, rows, hip
for KK, dst, P, E in ((KS, DST, 'LT', 'LTK_'), (KS2, DST2, 'LT2', 'LT2K_')):
    code, rows, hip = block(KK)
    s = ['/* Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later */',
         '/* XRS Lite (TEST81-LITE, TEST86-LITE): kernels (xrs/lite; spv.sh + ps5.sh + mklite.py). Gerado - nao editar.',
         ' * off = deslocamento dentro de %s_CODE (o injetor soma onde o bloco vai, lite.h). */' % P,
         '#pragma once', '#include "lsfg_types.h"',
         'enum { ' + ', '.join(E + n.split('_', 1)[1].upper() for n, *_ in KK) + ', %s_NK };' % P,
         'static const char *const %s_NAMES[%s_NK] = {' % (P, P) + ', '.join('"%s"' % n for n, *_ in KK) + '};',
         'static const struct lp_kernel %s_KERNELS[%s_NK] = {' % (P, P), *rows, '};',
         'static const uint32_t %s_HIPATCH[%d] = {%s};' % (P, max(len(hip), 1), ','.join(map(str, hip)) or '0'),
         '#define %s_NHIPATCH %d' % (P, len(hip)),
         'static const unsigned char %s_CODE[%d] = {%s};' % (P, len(code), ','.join(map(str, code)))]
    open(dst, 'w', newline='\n').write('\n'.join(s) + '\n')
    print(os.path.basename(dst), len(code), 'bytes,', len(hip), 'hipatch')
    for r in rows: print(r)
