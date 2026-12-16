"""(LPZ 2.x TEST93-TAA) Gera lsfg/taa_k.h com o kernel da captura do upscaler do jogo (cb_tc) - copia do mkicon.py.
Antes: (LPZ 2.x TEST81) Gera lsfg/icon_k.h com o kernel dos icones do mundo (cb_ic) - copia do mkcombo.py.
Antes: Gera lsfg/combo_k.h com os kernels do combo compilados para o PS5 (out/*.bin/.cache/.txt do ps5.sh).
O codigo vai no ELF; o injetor sobe ele para o espaco morto do pipe do XRS so quando o combo liga (combo.h).
uso: python -I mkcombo.py"""
import os, re, struct
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, 'out')
DST = os.path.join(H, '..', '..', 'lsfg', 'taa_k.h')
# nome, push (dwords), grupo local
KS = [('cb_tc', 2, 16)]

def kinfo(sid):   # o mesmo caminho do mklsfg/p75 (RADV com bytes no texto)
    d = open(os.path.join(OUT, sid + '.cache'), 'rb').read(); txt = open(os.path.join(OUT, sid + '.txt')).read()
    assert 'Shader disassembly is not supported' not in txt
    code = open(os.path.join(OUT, sid + '.bin'), 'rb').read(); i = d.find(code[:32]); assert i > 0
    base = i - 1320
    w = lambda o: struct.unpack_from('<I', d, o + base)[0]
    dis = txt.split('disasm:', 1)[1]
    assert 'scratch_load' not in dis and 'scratch_store' not in dis, sid
    r1, r2 = w(0xcc), w(0xd0); assert not (r2 & 1)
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


c, r1, r2, hits = kinfo('cb_tc')
code = c + b'\0' * (-len(c) % 256)
s = ['/* Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later */',
     '/* (TEST93-TAA) kernel da captura do upscaler do jogo (xrs/combo/cb_tc.comp; ps5.sh cb_tc + mktaa.py). Gerado - nao editar.',
     ' * off = 0: o injetor (mihawk/taa_hook.h) sobe o codigo para a area propria e usa o endereco dela. */',
     '#pragma once', '#include "lsfg_types.h"',
     'static const struct lp_kernel TC_KERNEL = {0, %#x, %#x, 16, 16, 1, 2, 0, 0};   /* cb_tc (%d bytes) */' % (r1, r2, len(c)),
     'static const uint32_t TC_HIPATCH[%d] = {%s};' % (max(len(hits), 1), ','.join(map(str, hits)) if hits else '0'),
     '#define TC_NHIPATCH %du' % len(hits),
     'static const unsigned char TC_CODE[%d] = {%s};' % (len(code), ','.join(map(str, code))), '']
open(DST, 'w', newline='\n').write('\n'.join(s))
print('taa_k.h: cb_tc %d bytes (bloco %d), rsrc1 %#x rsrc2 %#x, hipatch %s' % (len(c), len(code), r1, r2, hits))
