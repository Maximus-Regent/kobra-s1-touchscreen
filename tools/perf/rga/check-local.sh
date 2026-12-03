#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
bash -n build.sh
bash -n fetch-reference.sh
bash -n run-panel.sh
sh -n panel-session.sh
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
from pathlib import Path
import re
from types import SimpleNamespace

from kms_display import Scanout

for file in Path(".").glob("*.py"):
    compile(file.read_text(), str(file), "exec")
for script in ("panel-session.sh", "run-panel.sh"):
    body = Path(script).read_text()
    assert not re.search(r"[\x00-\x08\x0b-\x1f]", body), script
    for heredoc in re.findall(r"<<'PY'\n(.*?)\nPY", body, re.S):
        compile(heredoc, script, "exec")

calls = []
scanout = Scanout.__new__(Scanout)
scanout.device = SimpleNamespace(
    queue=lambda identifier: calls.append(("queue", identifier)),
    wait=lambda: calls.append(("settle",)) or 42,
)
scanout.pages = [(20, None, 1000), (21, None, 2000)]
scanout.pixels = 3000
scanout.back, scanout.pending, scanout.front = 0, None, None
scanout.damage, scanout.previous = [], []
scanout.copy = lambda page, *rect: calls.append(("repair", page, rect))

def software(pixels, destination, *_):
    calls.append(("software", pixels, destination))

def offload(pixels, page, *_):
    calls.append(("rga", pixels, page))
    return page == 0

scanout.write(software, 9, 0, 800, 480, 3200, True, offload)
assert calls == [("software", 9, 3000), ("rga", 9, 0), ("queue", 20)]
calls.clear()
scanout.write(software, 8, 16, 4, 2, 16, True, offload)
assert calls == [
    ("settle",), ("repair", 2000, (0, 800, 480)), ("software", 8, 3016),
    ("rga", 8, 1), ("software", 8, 2016), ("queue", 21)
]
assert scanout.settle() == 42 and scanout.front == 1
PY
arm-linux-gnueabihf-readelf -h artifacts/fb_rga.so | grep -E 'ARM|hard-float'
arm-linux-gnueabihf-nm -D --defined-only artifacts/fb_rga.so
if [ "$#" -eq 1 ]; then python3 summarize.py "$1"; fi
