W=~/lvglbuild-work
for so in $W/stock/lvgl-arm-linux-uclibc.so $W/tuned/lvgl-arm-linux-uclibc.so; do
  echo "== $so"
  arm-linux-gnueabihf-objdump -d --no-show-raw-insn $so | awk '/<lv_point_precise_set>:/{p=1} p{print} p&&/^$/{exit}' | head -12
done
grep -n "lv_value_precise_t;" -B3 $W/lvgl-src/src/misc/lv_types.h
