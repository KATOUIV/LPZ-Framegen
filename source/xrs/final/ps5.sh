# (TEST90 WP1) compiles the xrs/final kernels for the PS5 (RADV navi21 wave32, same as the rest of the XRS): spv/*.spv -> out/<name>.{txt,bin,cache}
# usage (WSL): bash spv.sh && bash ps5.sh   (then: python -I mkfinal.py -> ../../lsfg/final_k.h)
# binding types: 0 sampler, 2 sampled image, 3 storage image, 7 storage buffer; 8 = push constant bytes (EW, EH)
set -e; cd "$(dirname "$0")"; mkdir -p out
SH="${LPZ_SHADERS:-$(pwd)/../../shaders}"   # radvc.py, disasm2bin.py
export RADV_PERFTEST=cswave32 RADV_FORCE_FAMILY=navi21 VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/radeon_icd.json
c() { [ -f spv/$1.spv ] || return 0; RADV_DEBUG=shaders MESA_SHADER_CACHE_DISABLE=true python3 $SH/radvc.py spv/$1.spv $2 $3 "" > out/$1.txt 2>&1
  python3 $SH/disasm2bin.py out/$1.txt out/$1.bin > /dev/null
  RADVC_CACHE=out/$1.cache python3 $SH/radvc.py spv/$1.spv $2 $3 "" > /dev/null 2>&1
  printf "%-12s %6s bytes  scratch=%s\n" $1 $(stat -c %s out/$1.bin) $(grep -c 'scratch_' out/$1.txt); }
c gdec2 0,2,2,2,2,2,7,7,3,2,2,2,7,7,7,3 8
c lap2 0,2,2,2,7,7,3,2,2,2,2,2,2 8
c cam2 2,2,2,7,7 8
c lwa2 0,2,2,2,7,7,3 8
c lwb2 2,7,3 8
c mbl2 2,2,7,7,3,2 8
c mbl2r 2,2,7,7,3 8
