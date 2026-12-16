# usage (WSL or Git Bash with glslangValidator): bash spv.sh -> spv/*.spv (SPIR-V for the PC runner)
set -e; cd "$(dirname "$0")"; mkdir -p spv
V="glslangValidator -V --target-env vulkan1.1 -S comp"
$V vg_sync_gmont.comp -o spv/vg_sync_gmont.spv > spv/gmont.log || { cat spv/gmont.log; exit 1; }
$V cb_in.comp -o spv/cb_in.spv > spv/cb_in.log || { cat spv/cb_in.log; exit 1; }
$V -DDF=0.15 cb_a.comp -o spv/cb_a.spv > spv/cb_a.log || { cat spv/cb_a.log; exit 1; }
for st in 1 2 3 4; do for d in 0 1; do $V -DST=$st -DDIR=$d cb_m.comp -o spv/cb_m$st$d.spv > spv/cb_m.log || { cat spv/cb_m.log; exit 1; }; done; done
for k in cb_zh cb_zm cb_f1 cb_f2; do $V $k.comp -o spv/$k.spv > spv/$k.log || { cat spv/$k.log; exit 1; }; done
$V cb_cp.comp -o spv/cb_cp.spv > spv/cb_cp.log || { cat spv/cb_cp.log; exit 1; }
$V cb_dmw.comp -o spv/cb_dmw.spv > spv/cb_dmw.log || { cat spv/cb_dmw.log; exit 1; }
$V cb_ic.comp -o spv/cb_ic.spv > spv/cb_ic.log || { cat spv/cb_ic.log; exit 1; }
$V cb_bc.comp -o spv/cb_bc.spv > spv/cb_bc.log || { cat spv/cb_bc.log; exit 1; }
$V cb_tc.comp -o spv/cb_tc.spv > spv/cb_tc.log || { cat spv/cb_tc.log; exit 1; }   # (TEST93-TAA) captura do upscaler do jogo
$V -DGATE_FULL vg_sync_gmont.comp -o spv/vg_sync_gmont_g.spv > spv/gm_g.log || { cat spv/gm_g.log; exit 1; }
$V -DNOPV vg_sync_gmont.comp -o spv/vg_sync_gmont_n.spv > spv/gm_n.log || { cat spv/gm_n.log; exit 1; }
echo spv ok
