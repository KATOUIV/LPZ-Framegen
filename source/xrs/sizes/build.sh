#!/bin/bash
# (TEST94) XRS at other output sizes: compiles every XRS kernel of kern.py for one output size (WSL: glslangValidator + RADV navi21
# wave32, the same path as xrs/final/ps5.sh). usage: bash build.sh OUTDIR [OUT_W OUT_H] [XRS_SRC_DIR]
#   OUTDIR/<name>.spv .txt .bin .cache      no size = the 4K defaults of the sources (must give today's code)
set -e; HERE="$(cd "$(dirname "$0")" && pwd)"; OUT="$1"; OW="$2"; OH="$3"; XRS="${4:-$HERE/..}"; mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
SH="${LPZ_SHADERS:-$HERE/../../shaders}"   # radvc.py, disasm2bin.py
export RADV_PERFTEST=cswave32 RADV_FORCE_FAMILY=navi21 VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/radeon_icd.json
D=""; [ -n "$OW" ] && D="-DOUT_W=$OW -DOUT_H=$OH"
one() { IFS='|' read -r LAYER N DIR SRC DEF BND PUSH <<< "$1"
  cd "$XRS/$DIR"
  glslangValidator -V --target-env vulkan1.1 -S comp $D $DEF "$SRC" -o "$OUT/$N.spv" > "$OUT/$N.log" 2>&1 || { cat "$OUT/$N.log"; echo "FALHOU $N"; exit 1; }
  [ -n "$SPV_ONLY" ] && return 0
  RADV_DEBUG=shaders MESA_SHADER_CACHE_DISABLE=true python3 $SH/radvc.py "$OUT/$N.spv" $BND $PUSH "" > "$OUT/$N.txt" 2>&1
  python3 $SH/disasm2bin.py "$OUT/$N.txt" "$OUT/$N.bin" > /dev/null
  RADVC_CACHE="$OUT/$N.cache" python3 $SH/radvc.py "$OUT/$N.spv" $BND $PUSH "" > /dev/null 2>&1
}
export -f one; export XRS OUT D SH SPV_ONLY
python3 "$HERE/kern.py" | tr -d '\r' | xargs -d '\n' -P 8 -I{} bash -c 'one "$@"' _ {}
echo "ok $(ls "$OUT"/*.spv | wc -l) spv"
