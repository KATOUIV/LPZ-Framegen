# Compila os kernels do combo para o PS5 (RADV navi21 wave32, igual ao resto do XRS): spv/*.spv -> out/<nome>.{txt,bin,cache}
# uso (WSL): bash ps5.sh [so_este_kernel]   (depois: python -I mkcombo.py -> ../../lsfg/combo_k.h; p75.py troca o gmont no lsfg_pipe_ex.h)
set -e; cd "$(dirname "$0")"; mkdir -p out
SH="${LPZ_SHADERS:-$(pwd)/../../shaders}"   # radvc.py, disasm2bin.py
export RADV_PERFTEST=cswave32 RADV_FORCE_FAMILY=navi21 VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/radeon_icd.json
ONLY=$1
c() { [ -n "$ONLY" ] && [ "$ONLY" != "$1" ] && return 0; RADV_DEBUG=shaders MESA_SHADER_CACHE_DISABLE=true python3 $SH/radvc.py spv/$2.spv $3 $4 "" > out/$1.txt 2>&1
  python3 $SH/disasm2bin.py out/$1.txt out/$1.bin > /dev/null
  RADVC_CACHE=out/$1.cache python3 $SH/radvc.py spv/$2.spv $3 $4 "" > /dev/null 2>&1
  printf "%-14s %6s bytes  scratch=%s\n" $1 $(stat -c %s out/$1.bin) $(grep -c 'scratch_' out/$1.txt); }
c vg_sync_gmont vg_sync_gmont 0,2,2,2,2,2,7,7,3,2,2,2,7,7,7,2 8 &
c cb_in cb_in 2,2,2,2,2,2,7,7,3,3,3,3,3,3 8 &
c cb_a cb_a 0,2,2,2,2,2,2,3,7,7,2 0 &
c cb_dmw cb_dmw 2,3 8 &
c cb_zh cb_zh 2,2,7 0 &
c cb_zm cb_zm 7 0 &
c cb_f1 cb_f1 2,2,3,3,7 0 &
c cb_f2 cb_f2 2,3 0 &
c cb_cp cb_cp 7,2,3 8 &
c cb_ic cb_ic 2,2,2,2,2,7,7,3,3,3,3,3,3,3,2 8 &
c cb_bc cb_bc 2,2,2,2,2,2,7,7,7,7 0 &
c cb_tc cb_tc 2,2,2,2,2,2,7,7,7,7 8 &   # (TEST93-TAA) captura do upscaler do jogo (mihawk/taa_hook.h; depois: python -I mktaa.py)
c vg_gm_g vg_sync_gmont_g 0,2,2,2,2,2,7,7,3,2,2,2,7,7,7,2 8 &
c vg_gm_n vg_sync_gmont_n 0,2,2,2,2,2,7,7,3,2,2,2,7,7,7,2 8 &
wait
