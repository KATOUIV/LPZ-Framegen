# (RC25) kernels of the live key "meio_leve" (4K output only): SPIR-V + PS5 code (RADV navi21 wave32, as xrs/final/ps5.sh).
# usage (WSL): bash build.sh   then: python -I mkmeio.py -> ../../lsfg/meio_k.h
set -e; cd "$(dirname "$0")"; mkdir -p out spv
SH="${LPZ_SHADERS:-$(pwd)/../../shaders}"
export RADV_PERFTEST=cswave32 RADV_FORCE_FAMILY=navi21 VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/radeon_icd.json
c() { N=$1; BND=$2; SRC=$3; shift 3
  ( cd "$(dirname "$SRC")"; glslangValidator -V --target-env vulkan1.1 -S comp "$@" "$(basename "$SRC")" -o "$OLDPWD/spv/$N.spv" > "$OLDPWD/spv/$N.log" || { cat "$OLDPWD/spv/$N.log"; exit 1; } )
  RADV_DEBUG=shaders MESA_SHADER_CACHE_DISABLE=true python3 $SH/radvc.py spv/$N.spv $BND 8 "" > out/$N.txt 2>&1
  python3 $SH/disasm2bin.py out/$N.txt out/$N.bin > /dev/null
  RADVC_CACHE=out/$N.cache python3 $SH/radvc.py spv/$N.spv $BND 8 "" > /dev/null 2>&1
  printf "%-12s %6s bytes  scratch=%s\n" $N $(stat -c %s out/$N.bin) $(grep -c 'scratch_' out/$N.txt || true); }
G=0,2,2,2,2,2,7,7,3,2,2,2,7,7,7
c mbl3 2,2,7,7,3,2 mbl3.comp
c mbl3r 2,2,7,7,3 mbl3r.comp
c lap3 0,2,2,2,7,7,3,2,2,2,2,2,2 lap3.comp
c cam3a 2,2,2,7,7 ../final/cam2.comp -DCAM_A
c cam3b 2,2,2,7,7 ../final/cam2.comp -DCAM_B
c gdec3 $G,3 ../shaders/vg_sync_gdec_75.comp -DMEIO
c gdec4 $G,3 ../shaders/vg_sync_gdec_75.comp -DMEIO -DMEIO_L1
c gmont3 $G,2 ../combo/vg_sync_gmont.comp -DNOPV -DMEIO
c hudd3 2,7,3 ../shaders/vg_sync_hudd.comp -DMEIO
