cd /home/z/kobra/scratch/review/pipeline/shots
scp -q 'kobra:/useremain/tmp/review-pipeline/*.raw' 'kobra:/useremain/tmp/review-pipeline/*.shot' . && ssh kobra 'rm -rf /useremain/tmp/review-pipeline /tmp/review-pipeline; ls /useremain/tmp; grep MemAvailable /proc/meminfo'
python3 - <<'PY'
from PIL import Image
import glob
for f in glob.glob('*.raw') + glob.glob('*.shot'):
    im = Image.frombytes('RGBX', (800, 480), open(f, 'rb').read(), 'raw', 'BGRX').convert('RGB').rotate(180)
    im.save(f.rsplit('.', 1)[0] + '.png'); print(f)
PY
rm -f *.raw *.shot; ls
