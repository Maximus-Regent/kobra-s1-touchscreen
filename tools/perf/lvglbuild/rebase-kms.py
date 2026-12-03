"""Carry the loader and signal handler onto the published KMS snapshot."""

from pathlib import Path
import shutil


track = Path(__file__).resolve().parent
integ = track.parent.parent / 'integ' / 'app'
base = track / 'integ-base'
candidate = track / 'integ-candidate'
supervisor = (candidate / 'kobra-ui.sh').read_text()
start = supervisor.index('  if [ "$rc" -gt 128 ]')
end = supervisor.index('  [ $rc -eq 3 ]', start)
handler = supervisor[start:end]
cleanup = '  python kms_restore.py >> "$OUT" 2>&1\n'
if handler.endswith(cleanup):
    handler = handler[:-len(cleanup)]

for path in integ.iterdir():
    if path.is_file():
        shutil.copy2(path, base / path.name)
        shutil.copy2(path, candidate / path.name)

app = candidate / 'main.py'
source = app.read_text()
start = source.index("sys.path.insert(0, '/useremain/rinkhals/")
end = source.index('from moon import Moon', start)
source = source[:start] + '''HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lvgl_loader import lv, log_selection  # noqa: E402
''' + source[end:]
start = source.index('if use_tuned:')
end = source.index('SKIP_ONCE', start)
app.write_text(source[:start] + 'log_selection(log)\n\n' + source[end:])
path = candidate / 'kobra-ui.sh'
source = path.read_text()
assert source.count(cleanup) == 1
path.write_text(source.replace(cleanup, cleanup + handler, 1))
