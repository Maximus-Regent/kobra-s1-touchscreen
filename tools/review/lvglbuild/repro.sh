A=/home/z/kobra/scratch/perf/lvglbuild/artifacts/tuned/lvgl/lvgl-arm-linux-uclibc.so
B=/home/z/kobra/scratch/review/lvglbuild/rebuild/artifacts/tuned/lvgl/lvgl-arm-linux-uclibc.so
ls -l $A $B
for f in $A $B; do strings -n 8 $f | grep -c "lvglbuild-work"; strings -n 8 $f | grep "lvglbuild-work" | head -3; done
cmp -l $A $B | wc -l
# normalize the build path and compare
python3 - "$A" "$B" <<'P'
import sys
a=open(sys.argv[1],'rb').read(); b=open(sys.argv[2],'rb').read()
print(len(a), len(b))
P
diff <(arm-linux-gnueabihf-readelf -SW $A | awk '{print $2, $6}') <(arm-linux-gnueabihf-readelf -SW $B | awk '{print $2, $6}')
diff <(arm-linux-gnueabihf-objdump -d --no-show-raw-insn $A | sed 's/^ *[0-9a-f]*://' | grep -v '^$' | sed 's/[0-9a-f]\{5,8\}//g' | md5sum) <(arm-linux-gnueabihf-objdump -d --no-show-raw-insn $B | sed 's/^ *[0-9a-f]*://' | grep -v '^$' | sed 's/[0-9a-f]\{5,8\}//g' | md5sum) && echo "normalized disassembly identical"
