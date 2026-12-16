// XRS Lite (LPZ 2.0, TEST81-LITE): shared declarations of the lt_* passes (from the Viagens bench, fg_viagem/leve/glsl).
// Copyright (C) 2026 LPZ
// SPDX-License-Identifier: GPL-3.0-or-later
// Sizes come from the game, not constants:
//  RS  = EXT[0] x EXT[1]: area the game rendered this frame, in texels of its vector/depth textures (vg_ext);
//  MVS = textureSize of the depth texture (the game's allocation);
//  MV2Q = 960 / EW: game vector (pixels of the texture width EW, push constant) -> pixels of the Q grid (the XRS
//         passes use the same unit: 4K px = v * 3840 / EW);
//  QS  = output / 4. The XRS pipe only runs at 4K output (lp_out_ok), so QS is 960x540.
// Every pass leaves at once when the XRS Sync gate said "no time" (UI 408) or the mode is not 4 (UI 407), like the others.
#extension GL_EXT_samplerless_texture_functions : require
layout(push_constant) uniform Params { int EW, EH; } pc;
const ivec2 QS = ivec2(960, 540);
#define LT_GATE(ui) if ((ui).w[408] == 0u || (ui).w[407] != 4u) return
#define LT_RS(ext) vec2(float(max((ext).e[0], 1u)), float(max((ext).e[1], 1u)))
#define LT_MV2Q (960.0 / float(max(pc.EW, 1)))
// Z buffer of the splat: [0, NQ) = depth at the middle (t = 0.5), [NQ, 2 NQ) = depth at N (t = 1)
const int NQP = 960 * 540;
