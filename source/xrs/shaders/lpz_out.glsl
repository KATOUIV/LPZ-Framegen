// (TEST94) Output size of the XRS pipe = the game's display buffers. The defaults are the 4K pipe (lsfg_pipe_ex.h), whose code
// must not change: every expression below folds to the old literal. The 1440p / 1080p pipes are the same sources compiled with
// -DOUT_W=2560 -DOUT_H=1440 or -DOUT_W=1920 -DOUT_H=1080 (xrs/sizes/build.sh; same switch as mihawk/ovmenu.comp).
// Working grids: 1/4 (960x540 at 4K), 1/8, 1/16 (blocks of 16 px, rows rounded up) and 1/32 (rows rounded up).
// OPX / OPXF scale a position measured in 4K pixels (counter, menu and minimap boxes, screen zones).
// Copyright (C) 2026 LPZ
// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef OUT_W
#define OUT_W 3840
#define OUT_H 2160
#endif
#define OQ4W (OUT_W / 4)
#define OQ4H (OUT_H / 4)
#define OQ8W (OUT_W / 8)
#define OQ8H (OUT_H / 8)
#define OQ16W (OUT_W / 16)
#define OQ16H ((OUT_H + 15) / 16)
#define OQ32W (OUT_W / 32)
#define OQ32H ((OUT_H + 31) / 32)
#define OPX(x) ((x) * OUT_W / 3840)
#define OPXF(x) ((x) * (float(OUT_W) / 3840.0))
// (RC5) minimap at 30 at the smaller outputs (native 1080p/1440p): inside the minimap rectangle of vg_sync_gmont ([84,648) x
// [1772,2078) of 4K, scaled) the generated frame is the real N+1 and no later pass writes there (it trailed and flickered at
// native 1080p, also when the HUD layer misses it). GSTORE = imageStore of the generated frame that skips that rectangle.
// At 4K both are absent / plain imageStore (same SPIR-V).
#if OUT_W == 3840
#define GSTORE(i, p, v) imageStore(i, p, v)
#else
#define MM30(p) ((p).x >= (OUT_W * 84 / 3840) && (p).x < (OUT_W * 648 / 3840) && (p).y >= (OUT_W * 1772 / 3840) && (p).y < (OUT_W * 2078 / 3840))
#define GSTORE(i, p, v) { if (!MM30(p)) imageStore(i, p, v); }
#endif
// (RC8) UITF: read of the game HUD layer (uit) at an output pixel. At native sizes the layer may be bigger than the output
// (the game lays its UI out in a 3840x2160 design space): the pixel is scaled by layer width / output width (1 for a layer of
// the output size; a null layer has size 0 and reads pixel 0 = nothing). At 4K the plain texelFetch (same SPIR-V).
#if OUT_W == 3840
#define UITF(p) texelFetch(uit, p, 0)
#else
#define UITF(p) texelFetch(uit, ivec2(p) * textureSize(uit, 0).x / OUT_W, 0)
#endif
// (RC3) PXS / PXI: a LENGTH written in 4K output pixels (radius, probe step, blur length, a threshold on a vector length or a
// distance) that must keep the same screen fraction at the smaller outputs; PXA: an AREA (pixel count of an object) in 4K
// pixels or 1/4-grid pixels. At 4K they are the bare literal (same SPIR-V).
#if OUT_W == 3840
#define PXS(x) (x)
#define PXI(x) (x)
#define PXA(x) (x)
#else
#define PXS(x) ((x) * (float(OUT_W) / 3840.0))
#define PXI(x) (((x) * OUT_W + 1920) / 3840)
#define PXA(x) ((((x) * OUT_W) / 3840) * OUT_W / 3840)
#endif
