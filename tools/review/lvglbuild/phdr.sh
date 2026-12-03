W=~/lvglbuild-work
for so in $W/stock/lvgl-arm-linux-uclibc.so /home/z/kobra/scratch/perf/lvglbuild/artifacts/tuned/lvgl/lvgl-arm-linux-uclibc.so; do
 echo "== $so"; arm-linux-gnueabihf-readelf -lW $so | grep -E "LOAD|TLS|STACK|RELRO|DYNAMIC"
 arm-linux-gnueabihf-readelf -dW $so | grep -E "TEXTREL|FLAGS|BIND_NOW|SONAME"
 echo "undefined non-lv imports:"; arm-linux-gnueabihf-readelf --dyn-syms -W $so | awk '$7=="UND" && $8!=""{print $8}' | sort > /tmp/und.$(basename $(dirname $so)).txt; wc -l < /tmp/und.$(basename $(dirname $so)).txt
done
echo "imports only in tuned:"; comm -13 /tmp/und.stock.txt /tmp/und.lvgl.txt
