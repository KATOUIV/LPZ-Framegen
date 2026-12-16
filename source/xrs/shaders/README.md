# XRS shaders

GLSL compute sources of the kernels listed in `../../lsfg/lsfg_pipe_ex.h` (`EX_KERNELS`). The pipe header holds
the compiled code (RADV/ACO, gfx1030 wave32); these files are the sources it was built from. Project code is
GPL-3.0-or-later. (RC20) The FSR optical flow chain (`fsr_of_*`, the old `fsr3/` folder from the AMD FidelityFX SDK) is out:
its slots and those of `rg_fshz`, `rg_fsh`, `rg_solz`, `rg_sol` hold a bare `s_endpgm` (`../sizes/stub4k.py`).

| Kernel | Source | Defines |
|---|---|---|
| `vg_clear`, `vg_ext`, `rg_cam`, `rg_mov`, `rg_lab`, `rg_msk`, `rg_comp`, `rg_fshz`, `rg_fsh`, `rg_solz`, `rg_sol`, `reccol`, `rawmvh`, `rawdph`, `boxcopy`, `ovmenu`, `lpz_clear` | `<name>.comp` | - |
| `vg_sync_rsv`, `vg_sync_savedh`, `vg_sync_gate`, `vg_sync_hudm`, `vg_sync_hudd`, `vg_sync_mmc`, `vg_sync_mmap`, `vg_sync_pan`, `vg_sync_dec`, `vg_sync_decb`, `vg_sync_gdec`, `vg_sync_gmont`, `vg_sync_mbl`, `vg_sync_lens`, `vg_sync_rl4`, `vg_sync_rlm`, `vg_sync_rl8`, `vg_sync_rmn`, `vg_sync_lwa`, `vg_sync_lwb`, `vg_sync_lap` | `<name>.comp` | - |
| `hb2_cmclr` / `hb2_cmflip` | `hb2_cmclr.comp` | - / `-DFLIP` |
| `hb2_ovm2_p0` | `vg_ovm2.comp` | `-DPASSO=0` |
| `hb2_ovm2_h` / `hb2_ovm2_v` | `vg_ovm2.comp` | `-DPASSO=1 -DDIR=0` / `-DPASSO=1 -DDIR=1` |
| `hb2_ovm2_d` / `hb2_ovm2_dg` | `vg_ovm2.comp` | `-DPASSO=2` / `-DPASSO=2 -DVG_GEN` |
| `hb2_ovm2_o` / `hb2_ovm2_ok` | `vg_ovm2.comp` | `-DPASSO=2 -DOVL` / `-DPASSO=2 -DOVL -DOVLK` |
| `overlay` | `overlay.comp` | - (`-DOVS=0.6667` and `-DOVS=0.5` for the 1440p and 1080p counters) |

Notes:
- `common.glsl` is included by the `vg_*` passes and `rg_common.glsl` by the `rg_*` passes.
- The `overlay` slot of the pipe header holds an older counter; at run time the injector replaces it with the
  code in `../../mihawk/overlay_k*.h`, which is built from `overlay.comp`.
- Unused leftovers: the slots `vg_es_cam`, `vg_es_bg`, `vg_es_bgcp`, `vg_es_splat1`, `vg_es_splat2`, `vg_fill_fg`,
  `vg_fill_32/16/8/4/2/1`, `vg_ex_dmax`, `vg_es_compose` and `vg_blur` are still in the kernel table but no pass
  uses them, so their sources are not published here.

## Combo with MihawkGen (RC12)

With Optical flow = MihawkGen, the XRS combo (`../../mihawk/combo.h`) runs the MihawkGen network inside the XRS mid list,
in place of the Lossless chain: the pyramid, network and `final_C` passes of the MG pipe (`../../lsfg/lsfg_pipe_mg.h`, built by
`../../mihawk/mkpipe.py`), writing where Lossless writes. The network and its weights (`network.fgw`) come from PS5_MihawkGen
(github.com/mihawk-99/PS5_MihawkGen, GPL-3.0); the kernels are the ones already used by the "MihawkGen + Guard" engine.
