#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python=${KMS_TEST_PYTHON:-$HOME/venv-design/bin/python}
bash export.sh l8
replay=$(mktemp -d "$PWD/l8-replay.XXXXXX")
for name in kms_display.py fbdev_180.py main.py kobra-ui.sh app.sh; do
    cp "l8-base/$name" "$replay/"
done
patch --fuzz=0 -d "$replay" -p1 <PATCH-INTEG.diff
for name in kms_display.py fbdev_180.py main.py kobra-ui.sh app.sh kms-tunables.sh; do
    cmp "$replay/$name" "l8-app/$name"
done
for name in kobra-ui.sh app.sh kms-tunables.sh; do
    sh -n "$replay/$name"
done
"$python" -m py_compile l8-app/*.py

# Teach Startup's private-state fixture about the L8 Instant-nav fields. The
# candidate counterpart below exercises the actual constructor and idle mirror.
sed -n '/^from types import SimpleNamespace$/,/^PY$/p' ../startup/verify-host.sh |
    sed -e '$d' -e '/^scanout\._first_mirror =/a scanout._pending_snapshot = None\nscanout._staged = []' |
    PYTHONPATH="$PWD/l8-base" "$python" -
"$python" test_ownership.py l8-app -v

fixture=$replay/tunable-test
mkdir "$fixture"
(
    . "$replay/kms-tunables.sh"
    KMS_TUNABLE_STATE="$fixture/state"
    printf '739\n' > "$fixture/value"
    kms_tunable apply probe "$fixture/value" 0 64
    [[ $(cat "$fixture/value") == 739 && ! -e $KMS_TUNABLE_STATE ]]
    # The shell function accepts test files through the existing path parameter.
    kms_tunable apply probe "$fixture/value" 1 64
    [[ $(cat "$fixture/value") == 64 && $(cat "$KMS_TUNABLE_STATE/probe") == 739 ]]
    ! kms_tunable apply probe "$fixture/value" 1 2000
    kms_tunable restore probe "$fixture/value"
    [[ $(cat "$fixture/value") == 739 && ! -e $KMS_TUNABLE_STATE/probe ]]
)
echo 'PASS tunables are opt-in and recover the exact original value'
