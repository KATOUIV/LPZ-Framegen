# XRS kernels "2" (TEST90 WP1, tune `leve2`)

Cheaper versions of passes of the standard XRS mid list, same image (byte-exact on the PC bench). The injector swaps the
kernel of the existing pass (same bindings, same descriptor table) in `mihawk/final.h`; code block XC3 at 0x128000.
GPL-3.0-or-later.

| Kernel | Source | Replaces | Group | Notes |
|---|---|---|---|---|
| `gdec2` | `gdec2.comp` | `vg_sync_gdec` (pipe 75, `v140_merge/gath_fix/75`) | 8x8 | reads of mfwd/vcar/vnpc per direction (3 radii together), nc/s1..s4/hfrac unrolled; same selection order |
| `lap2` | `lap2.comp` (`-DLAP2_GROUP16` via the file) | `vg_sync_lap` | 16x16 | one thread per pixel; threads 0..15 take the 4x4-block decision into shared memory; (WP2) applies `sombra2` B |

| `cam2` | `cam2.comp` | `rg_cam` (only while the rigid detector is off: `memvet 0`, `camada 0`) | 128x1 | (WP2) camera of the frame for `sombra2` B; same model/solver as `rg_cam`, no subgroup ops; writes EXT[115..124]; RGB buffer as `rg_cam` |
| `lwa2` | `lwa2.comp` | `vg_sync_lwa` | 8x8 | (WP2) + weight (a) and caster half vector (g, b) of `sombra2` B; texel (0,0).a = frame mark |
| `lwb2` | `lwb2.comp` | `vg_sync_lwb` | 8x8 | (WP2) + opening/smoothing of a, passes g/b on |
| `mbl2` | `mbl2.comp` (+ `mbl2.glsl`) | `vg_sync_mbl` | 8x8 | (TEST92) + `blur2` object blur in place of part 1 (generated frame) |
| `mbl2r` | `mbl2r.comp` (`-DMBL2_REAL`) | - (extra pass, end of the real list) | 8x8 | (TEST92) `blur2` on the presented real frame (game buffer) |

## `sombra2` (TEST90 WP2, EXT word 113, live)

0 = off (byte-identical to the TEST86 image), 1 = A + B (default), 2 = only A, 3 = only B. The injector writes the effective value.

- **A** (`gdec2`): the car vector `vcar` of the 31b/31h rule only comes from a point nearer than the block (reversed Z, > 1.05x).
  Fixes the own car / character taking the light along the road vector (bridge). With the camera still (<= 6 of the 16 frame
  points moving) lying ground keeps the old loop (shadow a passing car casts towards the camera). Only blocks with |m| < 8 px.
- **B** (`cam2` -> `lwa2` -> `lwb2` -> `lap2`): on lying, moving ground of the static world (camera test of `rg_mov`), where the
  wide light of N and N+1 disagrees along the ground vector and agrees along the vector of a moving thing nearby (24 points at
  32/80/160 px), the pixel becomes `mix(c, 0.5 * (N(o + hv) + N+1(o - hv)), w)` (hv = half vector of the caster, whole pixels).
  The screen-fixed light test (`longe`, EXT[101]) keeps running as today; B only adds. Camera not valid (EXT[122] = 0): today's path.

`vg_ext` keeps its kernel; with `leve2` bit 8 only its dispatch shrinks to ceil(EW/32) x ceil(EH/32) (lsfg_build.h).

Build (WSL): `bash spv.sh && bash ps5.sh && python -I mkfinal.py` -> `../../lsfg/final_k.h`.

## `blur2` (TEST92-BLUR2, EXT words 96/97, live)

Strength 0..8 (default 4; 0 = off) and mask `blur2m` (default 7: 1 generated frame, 2 real frame, 4 shadow band). The same mask and
blur on both presented frames (`mbl2.glsl`). The pass and the swap exist only with `blur2` > 0 and `leve2` > 0 at the start.
The real frame is the game's own buffer: `mbl2r` runs after every pass of the frame that reads it; the next mid list reads it as N.
