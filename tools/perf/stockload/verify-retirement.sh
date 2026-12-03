#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
root=$PWD
base=/home/z/kobra/scratch/integ/stack/L17.2
deploy=/home/z/kobra/scratch/deploy
overlay=app-l172
delta=RETIREMENT-L17.2-r3.diff
tag=L17.2-r3
release=$(mktemp -d "$root/retirement/$(date -u +%Y%m%dT%H%M%SZ).XXXXXX")
exec > >(tee "$release/host-rehearsal.log") 2>&1
printf 'Evidence directory %s\n' "$release"
cp retirement/verify.py retirement/verify-terminal-rollback.py retirement/make-recovery.py retirement/promote-recovery.sh "$release/"
sha256sum "$release/verify.py" "$release/verify-terminal-rollback.py" "$release/make-recovery.py" "$release/promote-recovery.sh"
build=$(mktemp -d "$root/.retirement-build.XXXXXX")
trap 'rm -rf -- "$build"' EXIT
(
    cd "$base/app"
    sha256sum --quiet -c "$base/SHA256SUMS"
)
printf 'Verified %s base manifest ' "${base##*/}"
sha256sum "$base/SHA256SUMS" | cut -d ' ' -f 1
sha256sum "$base/app/main.py"
cp -a "$base/app" "$build/app"
: > "$build/$delta"
for source in retirement/"$overlay"/*; do
    name=${source##*/}
    original="$base/app/$name"
    left="a/app/$name"
    if [ ! -e "$original" ]; then
        original=/dev/null
        left=/dev/null
    fi
    rc=0
    diff -u --label "$left" --label "b/app/$name" "$original" "$source" >> "$build/$delta" || rc=$?
    [ "$rc" = 1 ]
done
patch --batch --fuzz=0 -p1 -d "$build" < "$build/$delta"
for source in retirement/"$overlay"/*; do
    cmp "$source" "$build/app/${source##*/}"
done

kit=$release/deploy-kit
mkdir "$kit"
cp "$deploy"/{deploy.sh,rollback.sh,transaction.py,journal.py,tree.py,printer_idle.py,dry-run.py} "$kit/"
cp "$build/app/reboot_guard.py" "$kit/"
PYTHONDONTWRITEBYTECODE=1 python3 - "$deploy/sync-stockload-guard.py" "$kit" <<'PY'
import importlib.util
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location('generator', sys.argv[1])
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)
kit = Path(sys.argv[2])
generator.SOURCE = kit / 'reboot_guard.py'
(kit / 'stockload_idle.py').write_text(generator.render(), encoding='utf-8')
PY
sha256sum "$kit"/*

pack_and_extract() {
    local tree=$1 output=$2 extract=$3
    (
        cd "$tree/app"
        find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > ../SHA256SUMS
    )
    tar -C "$tree" --sort=name --mtime='UTC 2026-12-02' --owner=0 --group=0 --numeric-owner -cf - app SHA256SUMS |
        gzip -n -1 > "$output"
    mkdir "$extract"
    tar -xzf "$output" -C "$extract"
    (
        cd "$extract/app"
        sha256sum --quiet -c ../SHA256SUMS
        sh -n kobra-ui.sh
        sh -n app.sh
        if command -v busybox >/dev/null 2>&1; then
            busybox sh -n kobra-ui.sh
            busybox sh -n app.sh
        fi
    )
}

archive="$build/$tag-stock-retirement.tar.gz"
pack_and_extract "$build" "$archive" "$build/exact"
mkdir "$build/recovery-tree"
cp -a "$base/app" "$build/recovery-tree/app"
for file in app.sh kobra-ui.sh stock_ui.py reboot_guard.py moon.py; do
    cp "$build/app/$file" "$build/recovery-tree/app/$file"
done
python3 "$release/make-recovery.py" "$build/recovery-tree/app/main.py" "$build/app/main.py"
touch "$build/recovery-tree/app/.keep-stock-ui"
recovery="$build/L17.2-r3-same-boot-recovery.tar.gz"
pack_and_extract "$build/recovery-tree" "$recovery" "$build/recovery-exact"
[ ! -e "$build/recovery-exact/app/.no-auto-reboot" ]
PYTHONDONTWRITEBYTECODE=1 python3 "$release/verify.py" "$build/exact/app" "$recovery"
PYTHONDONTWRITEBYTECODE=1 python3 "$release/verify-terminal-rollback.py" "$kit"
mv "$archive" "$recovery" "$build/$delta" "$release/"
sha256sum "$release/$tag-stock-retirement.tar.gz" "$release/L17.2-r3-same-boot-recovery.tar.gz"
printf 'Exact archive rehearsal passed\n'
