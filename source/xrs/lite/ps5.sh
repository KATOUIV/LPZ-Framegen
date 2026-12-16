# XRS Lite (TEST81-LITE): compiles the lt_* kernels for the PS5 (RADV navi21 wave32, same as the rest of the XRS): spv/*.spv -> out/<name>.{txt,bin,cache}
# usage (WSL): bash spv.sh && bash ps5.sh   (then: python -I mklite.py -> ../../lsfg/lite_k.h + lite2_k.h)
# binding types: 0 sampler, 2 sampled image, 3 storage image, 7 storage buffer; 8 = push constant bytes (EW, EH)
set -e; cd "$(dirname "$0")"; mkdir -p out
SH="${LPZ_SHADERS:-$(pwd)/../../shaders}"   # radvc.py, disasm2bin.py
export RADV_PERFTEST=cswave32 RADV_FORCE_FAMILY=navi21 VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/radeon_icd.json
c() { RADV_DEBUG=shaders MESA_SHADER_CACHE_DISABLE=true python3 $SH/radvc.py spv/$2.spv $3 $4 "" > out/$1.txt 2>&1
  python3 $SH/disasm2bin.py out/$1.txt out/$1.bin > /dev/null
  RADVC_CACHE=out/$1.cache python3 $SH/radvc.py spv/$2.spv $3 $4 "" > /dev/null 2>&1
  printf "%-12s %6s bytes  scratch=%s\n" $1 $(stat -c %s out/$1.bin) $(grep -c 'scratch_' out/$1.txt); }
c lt_cn lt_cn 7,3,3,7,2,2,3,3 8 &
c lt_cj lt_cj 2,2,7,7,7 8 &
c lt_cq lt_cq 2,7,7,3,7,2 8 &
c lt_hm lt_hm 2,7,7,3 8 &
c lt_splat lt_splat 2,2,7,7,7 8 &
c lt_vec lt_vec 2,2,7,3,3,7,7 8 &
wait
c lt_tile lt_tile 2,2,3,3,7,7 8 &
for s in 16 8 4 2 1; do c lt_jfa$s lt_jfa$s 2,3,7 8 & done
wait
c lt_lw lt_lw 2,2,2,2,3,7,7 8 &
c lt_fill lt_fill 0,2,7,2,3,2,2,2,2,2,2,2,2,3,7,7 8 &
c lt_comp lt_comp 0,2,2,2,2,3,2,2,7,7 8 &
c lt_tm lt_tm 2,7,7 8 &
c lt_dmw lt_dmw 2,3,7,7 8 &
c lt_rst lt_rst 7 8 &
wait
c cb_in_n cb_in_n 2,2,2,2,2,2,7,7,3,3,3,3,3,3 8 &
c cb_zh cb_zh 2,2,7 0 &
c cb_zm cb_zm 7 0 &
c cb_a_l cb_a_l 0,2,2,2,2,2,2,3,7,7 0 &
c cb_f1 cb_f1 2,2,3,3,7 0 &
c cb_f2 cb_f2 2,3 0 &
c lt_gdec_tm lt_gdec_tm 0,2,2,2,2,2,7,7,3,2,2,2,7,7,7,3 8 &
wait
c chk_cb_in chk_cb_in 2,2,2,2,2,2,7,7,3,3,3,3,3,3 8 &
c chk_cb_a chk_cb_a 0,2,2,2,2,2,2,3,7,7 0 &
c chk_gdec chk_gdec 0,2,2,2,2,2,7,7,3,2,2,2,7,7,7,3 8 &
wait
