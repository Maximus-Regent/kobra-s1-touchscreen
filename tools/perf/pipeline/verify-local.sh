#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
export PYTHONPATH=/home/z/design-host/pylv
py=/home/z/venv-design/bin/python
"$py" -m py_compile main.py moon.py kms_display.py kms_restore.py fbdev_180.py queued_pointer.py thumb_cache.py \
    pack_turntable.py turntable.py fix_panel_app.py fix_panel_probe.py verify_pointer.py verify_fix.py summarize_panel.py
"$py" verify_pointer.py
"$py" verify_fix.py

for script in ./*.sh; do
    bash -n "$script"
done
for script in app.sh kobra-ui.sh fix_panel_session.sh; do
    sh -n "$script"
done

check_dir=$(mktemp -d ./verify.XXXXXX)
trap 'rm -rf -- "$check_dir"' EXIT
for baseline in ../../../project/app ../baseline; do
    mkdir -p "$check_dir/app"
    cp "$baseline"/{main.py,moon.py,app.sh,kobra-ui.sh} "$check_dir/app/"
    patch -p1 -d "$check_dir/app" < PATCH.diff
    for file in main.py moon.py app.sh kobra-ui.sh fbdev_180.py kms_display.py kms_restore.py queued_pointer.py thumb_cache.py; do
        cmp "$file" "$check_dir/app/$file"
        rm -f -- "$check_dir/app/$file"
    done
    rmdir "$check_dir/app"
done
