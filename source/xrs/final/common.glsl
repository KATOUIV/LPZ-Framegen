// Shared declarations for the XRS compute passes.
// Push constants EW x EH: size of the game's motion-vector/depth textures. The area actually drawn this
// frame (dynamic resolution) is EXT[0] x EXT[1]. Game motion vectors are in EW x EH pixels, current -> previous.
// Copyright (C) 2026 LPZ
// SPDX-License-Identifier: GPL-3.0-or-later
#extension GL_EXT_samplerless_texture_functions : require
#include "../shaders/lpz_out.glsl"
#ifdef LAP2_GROUP16
layout(local_size_x = 16, local_size_y = 16) in;   // (TEST90 WP1) lap2: one thread per pixel
#else
layout(local_size_x = 8, local_size_y = 8) in;
#endif
layout(push_constant) uniform Params { int EW, EH; } pc;
#ifndef T_GEN
#define T_GEN 0.5
#endif
const float T = T_GEN;   // time of the generated frame (0 = previous, 1 = current)
