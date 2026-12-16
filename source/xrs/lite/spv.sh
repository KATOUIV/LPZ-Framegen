# XRS Lite (TEST81-LITE; TEST86-LITE + mascara do combo e gdec por blocos): SPIR-V (WSL or Git Bash with glslangValidator): bash spv.sh -> spv/*.spv
set -e; cd "$(dirname "$0")"; mkdir -p spv
V="glslangValidator -V --target-env vulkan1.1 -S comp"
for k in lt_cn lt_cj lt_cq lt_hm lt_splat lt_vec lt_tile lt_lw lt_fill lt_comp lt_tm lt_dmw lt_rst; do $V $k.comp -o spv/$k.spv > spv/$k.log || { cat spv/$k.log; exit 1; }; done
for s in 16 8 4 2 1; do $V -DPASSO_D=$s lt_jfa.comp -o spv/lt_jfa$s.spv > spv/lt_jfa.log || { cat spv/lt_jfa.log; exit 1; }; done
# (TEST86-LITE) lista "Lite + XRS": a mascara do combo (fontes em ../combo) e o gdec do XRS que sai cedo fora dos blocos marcados
$V -DLT_TM lt_gdec.comp -o spv/lt_gdec_tm.spv > spv/lt_gdec.log || { cat spv/lt_gdec.log; exit 1; }
$V -DLT_NN ../combo/cb_in.comp -o spv/cb_in_n.spv > spv/cb_in.log || { cat spv/cb_in.log; exit 1; }
$V -DDF=0.15 -DLITE_F ../combo/cb_a.comp -o spv/cb_a_l.spv > spv/cb_a.log || { cat spv/cb_a.log; exit 1; }
for k in cb_zh cb_zm cb_f1 cb_f2; do $V ../combo/$k.comp -o spv/$k.spv > spv/$k.log || { cat spv/$k.log; exit 1; }; done
# conferencia: sem as chaves novas, as fontes dao o mesmo SPIR-V do combo e do EX (o binario do console vem dele)
$V ../combo/cb_in.comp -o spv/chk_cb_in.spv > /dev/null; $V -DDF=0.15 ../combo/cb_a.comp -o spv/chk_cb_a.spv > /dev/null; $V lt_gdec.comp -o spv/chk_gdec.spv > /dev/null
echo spv ok
