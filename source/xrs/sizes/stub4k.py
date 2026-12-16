"""(RC20) the optical flow chain out of the 4K tables (lsfg/lsfg_pipe_ex.h): the kernels of mkexsz.STUB (fsr_of_*, rg_fsh/rg_fshz,
rg_sol/rg_solz; left out of the LEVE mid list, the only list the injector builds since RC20) become a bare s_endpgm in a 256-byte
slot, as at 1440/1080 since RC8. Rows, passes, images and constants stay (same kernel numbers, EX_KW/EX_SK, 94 MiB layout); the
following kernels move down and HIPATCH is shifted with them. Idempotent. Run after swap4k.py and before mkexsz.py.
usage: python -I stub4k.py
Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later"""
import os, re, struct
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(HERE, '..', '..', 'lsfg', 'lsfg_pipe_ex.h')
STUB = {'fsr_of_prepare_luma4', 'fsr_of_luminance_pyramid', 'fsr_of_search', 'fsr_of_filter', 'fsr_of_scale', 'rg_fshz', 'rg_fsh', 'rg_solz', 'rg_sol'}
H = open(P, encoding='utf-8').read()
mk = re.search(r'(static const struct lp_kernel EX_KERNELS\[\] = \{\n)(.*?)(\n\};)', H, re.S)
rows = [re.match(r'  \{(0x[0-9a-f]+|\d+), (.*)\}, /\* (\w+) \*/$', l) for l in mk.group(2).split('\n')]
assert all(rows)
mh = re.search(r'static const uint32_t EX_HIPATCH\[(\d+)\] = \{([^}]*)\};', H); HIP = [int(x) for x in mh.group(2).split(',')]
mc = re.search(r'static const unsigned char EX_CODE\[(\d+)\] = \{([^}]*)\};', H); CODE = bytes(int(x) for x in mc.group(2).split(','))
offs = [int(r.group(1), 0) for r in rows] + [len(CODE)]
code = b''; hip = []; out = []
for i, r in enumerate(rows):
    a, b = offs[i], offs[i + 1]; n = r.group(3); off = len(code)
    if n in STUB: new = struct.pack('<I', 0xBF810000) + b'\0' * 252; hp = []
    else: new = CODE[a:b]; hp = [h - a // 4 for h in HIP if a // 4 <= h < b // 4]
    assert len(new) % 256 == 0 or i == len(rows) - 1
    code += new; hip += [off // 4 + h for h in hp]
    out.append('  {%#x, %s}, /* %s */' % (off, r.group(2), n))
mark = 0x60000
assert len(code) <= mark, hex(len(code))
H = H[:mk.start(2)] + '\n'.join(out) + H[mk.end(2):]
H = H.replace(mh.group(0), 'static const uint32_t EX_HIPATCH[%d] = {%s};' % (len(hip), ','.join(map(str, hip))))
mc = re.search(r'static const unsigned char EX_CODE\[(\d+)\] = \{([^}]*)\};', H)
H = H[:mc.start()] + 'static const unsigned char EX_CODE[%d] = {%s};' % (len(code), ','.join(map(str, code))) + H[mc.end():]
ms = re.search(r'(  EX_KERNELS, EX_IMAGES, EX_PASSES, EX_HIPATCH, EX_CONSTS, EX_CODE,\n  )(\d+), (\d+), (\d+), (\d+), (\d+), (\d+),', H)
H = H[:ms.start()] + '%s%s, %s, %s, %d, %s, %d,' % (ms.group(1), ms.group(2), ms.group(3), ms.group(4), len(hip), ms.group(6), len(code)) + H[ms.end():]
open(P, 'w', encoding='utf-8', newline='\n').write(H)
print('stub4k: code %d -> %d bytes, hipatch %d -> %d' % (len(CODE), len(code), len(HIP), len(hip)))
