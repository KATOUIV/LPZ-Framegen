"""(TEST94) XRS at other output sizes: the list of XRS kernels whose code is compiled per output size.
One row per kernel: name, folder (under xrs/, or ../mihawk), source, glslang defines. The binding types and the
push-constant size come from the pipe tables (the first pass that uses the kernel), so they cannot drift.
'ex' rows are kernels of lsfg_pipe_ex.h (by their name in EX_KERNELS); 'fn' rows are the kernels "2" (final_k.h).
Copyright (C) 2026 LPZ - SPDX-License-Identifier: GPL-3.0-or-later"""
# (RC20) the FSR optical flow kernels (fsr_of_*, xrs/shaders/fsr3) are out: a bare s_endpgm in the tables (stub4k.py, mkexsz STUB)
EXK = [  # name in EX_KERNELS, folder, source, defines
 ('vg_clear', 'shaders', 'vg_clear.comp', ''), ('vg_ext', 'shaders', 'vg_ext_75.comp', ''),
 ('vg_sync_rsv', 'shaders', 'vg_sync_rsv.comp', ''), ('reccol', 'shaders', 'reccol.comp', ''),
 ('rawmvh', 'shaders', 'rawmvh.comp', ''), ('rawdph', 'shaders', 'rawdph.comp', ''), ('boxcopy', 'shaders', 'boxcopy.comp', ''),
 ('vg_sync_savedh', 'shaders', 'vg_sync_savedh.comp', ''), ('vg_sync_gate', 'shaders', 'vg_sync_gate.comp', ''),
 ('vg_sync_hudm', 'shaders', 'vg_sync_hudm.comp', ''), ('vg_sync_hudd', 'shaders', 'vg_sync_hudd.comp', ''),
 ('vg_sync_mmc', 'shaders', 'vg_sync_mmc.comp', ''), ('vg_sync_mmap', 'shaders', 'vg_sync_mmap.comp', ''),
 ('vg_sync_pan', 'shaders', 'vg_sync_pan.comp', ''), ('vg_sync_decb', 'shaders', 'vg_sync_decb.comp', ''),
 ('lpz_clear', 'shaders', 'lpz_clear.comp', ''),
 ('rg_cam', 'shaders', 'rg_cam.comp', ''), ('rg_mov', 'shaders', 'rg_mov.comp', ''), ('rg_lab', 'shaders', 'rg_lab.comp', ''),
 ('vg_sync_gdec', 'shaders', 'vg_sync_gdec_75.comp', ''), ('vg_sync_gmont', 'combo', 'vg_sync_gmont.comp', ''),
 ('vg_sync_mbl', 'shaders', 'vg_sync_mbl.comp', ''), ('vg_sync_lens', 'shaders', 'vg_sync_lens.comp', ''),
 ('vg_sync_rl4', 'shaders', 'vg_sync_rl4.comp', ''), ('vg_sync_rlm', 'shaders', 'vg_sync_rlm.comp', ''),
 ('vg_sync_rl8', 'shaders', 'vg_sync_rl8.comp', ''), ('vg_sync_rmn', 'shaders', 'vg_sync_rmn.comp', ''),
 ('vg_sync_lwa', 'shaders', 'vg_sync_lwa.comp', ''), ('vg_sync_lwb', 'shaders', 'vg_sync_lwb.comp', ''),
 ('vg_sync_lap', 'shaders', 'vg_sync_lap.comp', ''), ('rg_msk', 'shaders', 'rg_msk.comp', ''), ('rg_comp', 'shaders', 'rg_comp.comp', ''),
 ('rg_fshz', 'shaders', 'rg_fshz.comp', ''), ('rg_fsh', 'shaders', 'rg_fsh.comp', ''), ('rg_solz', 'shaders', 'rg_solz.comp', ''),
 ('rg_sol', 'shaders', 'rg_sol.comp', ''),
 ('ovmenu', '../mihawk', 'ovmenu.comp', ''),
 ('hb2_ovm2_dg', 'shaders', 'vg_ovm2.comp', '-DPASSO=2 -DVG_GEN'), ('hb2_ovm2_o', 'shaders', 'vg_ovm2.comp', '-DPASSO=2 -DOVL'),
 ('hb2_ovm2_p0', 'shaders', 'vg_ovm2.comp', '-DPASSO=0'), ('hb2_ovm2_h', 'shaders', 'vg_ovm2.comp', '-DPASSO=1 -DDIR=0'),
 ('hb2_ovm2_v', 'shaders', 'vg_ovm2.comp', '-DPASSO=1 -DDIR=1'), ('hb2_ovm2_d', 'shaders', 'vg_ovm2.comp', '-DPASSO=2'),
 ('hb2_cmflip', 'shaders', 'hb2_cmclr.comp', '-DFLIP'), ('hb2_cmclr', 'shaders', 'hb2_cmclr.comp', ''),
 ('hb2_ovm2_ok', 'shaders', 'vg_ovm2.comp', '-DPASSO=2 -DOVL -DOVLK'),
]
FNK = [  # kernels "2" (final/ps5.sh): name, binding types, push bytes
 ('gdec2', '0,2,2,2,2,2,7,7,3,2,2,2,7,7,7,3', 8), ('lap2', '0,2,2,2,7,7,3,2,2,2,2,2,2', 8), ('cam2', '2,2,2,7,7', 8),
 ('lwa2', '0,2,2,2,7,7,3', 8), ('lwb2', '2,7,3', 8), ('mbl2', '2,2,7,7,3,2', 8), ('mbl2r', '2,2,7,7,3', 8),
]
if __name__ == '__main__':   # rows for build.sh: layer|name|folder|source|defines|bindings|push
    import os, re, sys
    H = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lsfg', 'lsfg_pipe_ex.h'), encoding='utf-8').read()
    names = re.findall(r'\}, /\* (\S+) \*/', H.split('EX_IMAGES')[0])
    npush = [int(m.group(1)) for m in re.finditer(r'\{0x[0-9a-f]+, 0x[0-9a-f]+, 0x[0-9a-f]+, \d+, \d+, \d+, (\d+), \d+, \d+\}', H.split('EX_IMAGES')[0])]
    P = [(int(m.group(1)), m.group(2)) for m in re.finditer(r'\n  \{(\d+), \d+, \d+, \d+, \d+, \d+, "([^"]*)"', H.split('EX_PASSES')[1].split('EX_HIPATCH')[0])]
    TY = {'P': '0', 'T': '2', 'I': '3', 'B': '7', 'U': '6'}
    for n, d, s, df in EXK:
        k = names.index(n); ty = next(t for kk, t in P if kk == k)
        print('|'.join(['ex', n, d, s, df, ','.join(TY[c] for c in ty), str(npush[k] * 4)]))
    for n, b, p in FNK: print('|'.join(['fn', n, 'final', n + '.comp', '', b, str(p)]))
