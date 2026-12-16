# (TEST90 WP1) kernels "2" of the XRS (xrs/final): SPIR-V (WSL with glslangValidator): bash spv.sh -> spv/*.spv
set -e; cd "$(dirname "$0")"; mkdir -p spv
V="glslangValidator -V --target-env vulkan1.1 -S comp"
for k in gdec2 lap2 cam2 lwa2 lwb2 mbl2 mbl2r; do [ -f $k.comp ] && { $V $k.comp -o spv/$k.spv > spv/$k.log || { cat spv/$k.log; exit 1; }; }; done
echo spv ok
