#!/bin/bash
ssh kobra 'export LD_LIBRARY_PATH=/ac_lib/lib/third_lib; /ac_lib/lib/third_bin/ffmpeg -hide_banner -decoders 2>/dev/null | grep -iE " png| bmp"; python - <<PY
import zipfile, os, glob
G="/useremain/app/gk/gcodes"
for p in sorted(glob.glob(G+"/*.gcode.3mf"))[:6]:
    z=zipfile.ZipFile(p)
    for n in z.namelist():
        if n.endswith(".png"):
            d=z.read(n)[:24]
            print(os.path.basename(p)[:40], n, int.from_bytes(d[16:20],"big"), int.from_bytes(d[20:24],"big"), d[25:26])
PY
ls /useremain/app/gk/gcodes/test_model | head; ls -la /tmp/kobra-thumbs 2>/dev/null | head; ls /useremain/app/gk/gcodes/.thumbs 2>/dev/null | head'
