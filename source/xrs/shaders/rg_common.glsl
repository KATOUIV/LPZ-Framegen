// Shared declarations for the rg_* passes (rigid moving objects, i.e. cars, tracked on a 960x540 grid).
// Copyright (C) 2026 LPZ
// SPDX-License-Identifier: GPL-3.0-or-later
#extension GL_EXT_samplerless_texture_functions : require
#include "lpz_out.glsl"
layout(push_constant) uniform Params { int EW, EH; } pc;
const int QW = OQ4W, QH = OQ4H, MAXC = 8;   // working grid and maximum number of tracked cars
const vec2 OS = vec2(OUT_W, OUT_H);   // output size
// Layout of the RGB buffer (65536 uints):
//  [0..5] camera motion (rotation, translation), [6] focal length, [7] car count, [8] rigid pass on,
//  [9] component count, [12] detector on, [16..31] moving flags of a 4x4 screen grid
//  CB  car table, 16 uints per car: mean vector xy, depth, background vector xy, -, -, box x0 y0 x1 y1, component
//  TL  component of each 8x8 tile (0xFFFF = none)
//  ST  per-component records (NS fields), PT camera sample points
const int CB = 64, RB = 256, TC = 9216, TL = 17408, ST = 25600, NS = 24, CP = 26624, QSB = 33536, PT = 33600;
// camera sample points: a 96x54 grid over the working grid (10 px apart at 4K)
#if OUT_W == 3840
#define PTQ(i) ivec2(((i) % 96) * 10, ((i) / 96) * 10)
#else
#define PTQ(i) ivec2(((i) % 96) * QW / 96, ((i) / 96) * QH / 54)
#endif
const int TW = OQ32W, TH = OQ32H, NT = TW * TH, NPT = 96 * 54, NCG = 21;   // 8x8 tile grid and camera sample count
// Fields of an ST record
const int S_N = 0, S_Z = 1, S_N2 = 2, S_Z2 = 3, C_N = 4, C_VX = 5, C_VY = 6, C_CX = 7, C_CY = 8, B_X0 = 9, B_Y0 = 10, B_X1 = 11, B_Y1 = 12,
          D_X = 13, D_Y = 14, R_N = 15, R_VX = 16, R_VY = 17, F_N = 18, F_VX = 19, F_VY = 20, CAR = 21, G_L = 22, G_N = 23;
// Rotates P by the axis-angle vector w (Rodrigues).
vec3 rotv(vec3 w, vec3 P) { float th = length(w); if (th < 1e-12) return P; vec3 k = w / th; return P * cos(th) + cross(k, P) * sin(th) + k * dot(k, P) * (1.0 - cos(th)); }
// Per-tile statistics in TSB (TSN ints per tile): moving count, sum Z*4096, sum V*8, sum camera V*8, sum (V*8)^2,
// static count, sum of static V*8, bounding box of the moving pixels (960 grid).
const int T_N = 0, T_Z = 1, T_VX = 2, T_VY = 3, T_CX = 4, T_CY = 5, T_V2X = 6, T_V2Y = 7, T_BN = 8, T_BX = 9, T_BY = 10, T_X0 = 11, T_Y0 = 12, T_X1 = 13, T_Y1 = 14, TSF = 15, TSN = 16;
