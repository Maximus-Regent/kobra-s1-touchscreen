#!/usr/bin/env bash
# Rebuild and verify the R3 retirement on a frozen release tree. Host only.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
anchor=$(realpath /home/z/kobra/scratch/integ/stack/L17.10-REL)
reviewed=$root/20261203T035751Z.PGes6m
deploy=/home/z/kobra/scratch/deploy
snapshot=$root/native/fx_snapshot/fx_snapshot.so
target=$(realpath "${1:-$anchor}")
tag=${target##*/}
[[ $tag =~ ^[a-zA-Z0-9][a-zA-Z0-9._+-]*$ && $# -le 1 ]]
files=(app.sh kobra-ui.sh main.py moon.py reboot_guard.py stock_ui.py)
seed=$root/RETIREMENT-L17.10-REL.diff
destination=$(mktemp -d "$root/$tag-$(date -u +%Y%m%dT%H%M%SZ).XXXXXX")
work=$(mktemp -d /tmp/stockload-retirement-release.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
exec > >(tee "$destination/host-rehearsal.log") 2>&1
printf 'Release evidence %s\n' "$destination"

printf '%s  %s\n' 169cc1162830cacd796c0fef00769fa936447b9af3cdffd825ba783f4e931f57 "$anchor/SHA256SUMS" |
    sha256sum --quiet -c -
for base in "$anchor" "$target"; do
    (cd "$base/app" && sha256sum --quiet -c ../SHA256SUMS)
    sha256sum "$base/SHA256SUMS"
done
mkdir "$work/anchor" "$work/candidate" "$work/recovery"
cp -a "$anchor/app" "$work/anchor/"
patch --batch --forward --fuzz=0 --no-backup-if-mismatch -p1 -d "$work/anchor" < "$seed"

delta=$destination/RETIREMENT-$tag.diff
cp -a "$target/app" "$work/candidate/"
if [[ $target == "$anchor" ]]; then
    cp "$seed" "$delta"
else
    for file in "${files[@]}"; do
        original=$anchor/app/$file
        current=$target/app/$file
        fixed=$work/anchor/app/$file
        merged=$work/$file
        left=a/app/$file
        if [[ -f $original ]]; then
            if ! git merge-file -p --diff3 -L "$tag" -L L17.10-REL -L retirement "$current" "$original" "$fixed" > "$merged"; then
                cp "$merged" "$destination/$file.conflict"
                printf 'Cannot rebase %s. See %s/%s.conflict\n' "$file" "$destination" "$file" >&2
                exit 1
            fi
        else
            if [[ -e $current ]]; then cmp "$current" "$fixed"; fi
            cp "$fixed" "$merged"
            [[ -f $current ]] || { current=/dev/null; left=/dev/null; }
        fi
        rc=0
        diff -u --label "$left" --label "b/app/$file" "$current" "$merged" >> "$delta" || rc=$?
        ((rc <= 1))
    done
fi
patch --batch --forward --fuzz=0 --no-backup-if-mismatch -p1 -d "$work/candidate" < "$delta"
for file in "${files[@]}"; do
    expected=$work/anchor/app/$file
    [[ $target == "$anchor" ]] || expected=$work/$file
    cmp "$expected" "$work/candidate/app/$file"
done
printf 'Verified zero-fuzz patch %s\n' "$delta"

check_snapshot() {
    python3 -B - "$deploy" "$1" <<'PY'
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])
from package import check_snapshot

check_snapshot(Path(sys.argv[2]))
PY
}
check_snapshot "$(dirname "$snapshot")"
if [[ -e $work/candidate/app/fx_snapshot.so || -L $work/candidate/app/fx_snapshot.so ]]; then
    check_snapshot "$work/candidate/app"
else
    install -m 0644 "$snapshot" "$work/candidate/app/"
fi

cp "$reviewed"/{make-recovery.py,promote-recovery.sh,verify-terminal-rollback.py} "$destination/"
cp "$root/verify-release.py" "$destination/"
mkdir "$destination/deploy-kit"
cp "$reviewed/deploy-kit/"* "$destination/deploy-kit/"
cp "$deploy"/{transaction.py,dry-run.py} "$destination/deploy-kit/"
cmp "$destination/deploy-kit/reboot_guard.py" "$work/candidate/app/reboot_guard.py"

cp -a "$target/app" "$work/recovery/"
for file in app.sh kobra-ui.sh moon.py reboot_guard.py stock_ui.py fx_snapshot.so; do
    cp -p "$work/candidate/app/$file" "$work/recovery/app/$file"
done
python3 -B "$destination/make-recovery.py" "$work/recovery/app/main.py" "$work/candidate/app/main.py"
touch "$work/recovery/app/.keep-stock-ui"

pack_and_verify() {
    local tree=$1 archive=$2 exact=$3
    [[ ! -e $tree/app/.no-auto-reboot && ! -e $tree/app/.skip-once ]]
    (
        cd "$tree/app"
        find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > ../SHA256SUMS
    )
    tar -C "$tree" --sort=name --mtime='UTC 2026-12-03' --owner=0 --group=0 --numeric-owner -cf - app SHA256SUMS |
        gzip -n -1 > "$archive"
    mkdir "$exact"
    tar -xzf "$archive" -C "$exact"
    check_snapshot "$exact/app"
    (
        cd "$exact/app"
        sha256sum --quiet -c ../SHA256SUMS
        dash -n app.sh
        dash -n kobra-ui.sh
    )
}

candidate=$destination/$tag-stock-retirement.tar.gz
recovery=$destination/$tag-same-boot-recovery.tar.gz
pack_and_verify "$work/candidate" "$candidate" "$work/exact"
pack_and_verify "$work/recovery" "$recovery" "$work/recovery-exact"
python3 -B "$destination/verify-release.py" "$reviewed/verify.py" "$destination" "$work/exact/app" "$recovery"
python3 -B "$destination/verify-terminal-rollback.py" "$destination/deploy-kit"
(
    cd "$destination"
    sha256sum "${candidate##*/}" "${recovery##*/}" | tee SHA256SUMS
    printf '%s\n' "$tag" > release-name
)
bash "$root/panel-session.sh" --prepare "$destination" "$destination/panel-kit"
printf 'Exact release archives and deploy tar passed. Use:\nsource %s/panel-session.sh %s\n' "$root" "$destination"
