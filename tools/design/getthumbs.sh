#!/bin/bash
D=/home/z/kobra/scratch/design/evidence/src-thumbs; mkdir -p $D
ssh kobra 'mkdir -p /tmp/design-th && cd /tmp/design-th && python - <<PY
import zipfile, glob, os
G="/userdata/app/gk/printer_data/gcodes"
fs=sorted(glob.glob(G+"/*.gcode.3mf"))
for i,p in enumerate([fs[0], fs[len(fs)//2], fs[-1]]):
    z=zipfile.ZipFile(p)
    for n in ("Metadata/plate_1.png","Metadata/plate_1_small.png"):
        if n in z.namelist():
            open("t%d_%s"%(i,os.path.basename(n)),"wb").write(z.read(n))
    print(i, os.path.basename(p))
PY
ls -la /tmp/design-th; ls /userdata/app/gk/printer_data/gcodes | wc -l; ls /useremain/home/rinkhals/apps/90-kobra-ui/cache | head -5; ls /useremain/home/rinkhals/apps/90-kobra-ui/cache | wc -l'
scp -q 'kobra:/tmp/design-th/*.png' $D/ && ssh kobra 'rm -rf /tmp/design-th'
cd $D && python3 -c "
from PIL import Image; import glob
for f in sorted(glob.glob('*.png')):
    im=Image.open(f); print(f, im.mode, im.size, im.getbbox() if im.mode!='RGBA' else im.split()[3].getbbox())
"
