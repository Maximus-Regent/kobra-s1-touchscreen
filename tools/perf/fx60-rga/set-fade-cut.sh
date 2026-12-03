#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
work=${1:?Supply the private rebased workspace}
[[ $work == .build/* ]]
python3 -I - "$work/new3/instant_nav.py" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
switch = "        self.neon = None\n"
assert source.count(switch) == 1 and "        if self.effect == 'fade':\n" not in source
path.write_text(source.replace(switch, "        if self.effect == 'fade':\n            self.effect = 'cut'\n" + switch))
PY
