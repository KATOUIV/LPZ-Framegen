"""(LPZ 2.0 TEST90 WP1) Gera lsfg/final_k.h com os kernels "2" do XRS (xrs/final/*.comp; spv.sh + ps5.sh) - copia do mklite.py.
Bloco de codigo proprio XC3 (mihawk/final.h). uso: python -I mkfinal.py"""
import os, re, struct
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, 'out')
DST = os.path.join(H, '..', '..', 'lsfg', 'final_k.h')
# nome, push (dwords), grupo local x, y (a ordem = enum FK_*)
KS = [('gdec2', 2, 8, 8), ('lap2', 2, 16, 16), ('cam2', 2, 128, 1), ('lwa2', 2, 8, 8), ('lwb2', 2, 8, 8), ('mbl2', 2, 8, 8), ('mbl2r', 2, 8, 8)]
assert all(os.path.exists(os.path.join(OUT, k[0] + '.bin')) for k in KS), 'rode spv.sh + ps5.sh'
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
code, rows, hip = block(KS)
s = ['/* Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later */',
     '/* XRS kernels "2" (TEST90 WP1, tune leve2): xrs/final (spv.sh + ps5.sh + mkfinal.py). Gerado - nao editar.',
     ' * off = deslocamento dentro de FN_CODE (o injetor soma onde o bloco vai, final.h). */',
     '#pragma once', '#include "lsfg_types.h"',
     'enum { ' + ', '.join('FK_' + n.upper() for n, *_ in KS) + ', FN_NK };',
     'static const char *const FN_NAMES[FN_NK] = {' + ', '.join('"%s"' % n for n, *_ in KS) + '};',
     'static const struct lp_kernel FN_KERNELS[FN_NK] = {', *rows, '};',
     'static const uint32_t FN_HIPATCH[%d] = {%s};' % (max(len(hip), 1), ','.join(map(str, hip)) or '0'),
     '#define FN_NHIPATCH %d' % len(hip),
     'static const unsigned char FN_CODE[%d] = {%s};' % (len(code), ','.join(map(str, code)))]
open(DST, 'w', newline='\n').write('\n'.join(s) + '\n')
print(os.path.basename(DST), len(code), 'bytes,', len(hip), 'hipatch')
for r in rows: print(r)
for n, np_, lx, ly in KS:
    c, r1, r2, hits = kinfo(n); print('%-8s vgpr %d sgpr %d lds %d' % (n, ((r1 & 63) + 1) * 8, (((r1 >> 6) & 15) + 1) * 8, ((r2 >> 15) & 0x1ff) * 512))
