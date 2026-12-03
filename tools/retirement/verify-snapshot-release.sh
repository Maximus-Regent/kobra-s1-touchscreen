#!/usr/bin/env bash
# Host-only, using the cached ARM runtime and QEMU.
set -euo pipefail
root=/home/z/kobra
here=$root/scratch/perf/stockload/retirement
perf=$root/scratch/perf
integ=$root/scratch/integ
release=${1:?Pass the release evidence directory}
lvwork=${LVGL_WORK:-/home/z/lvglbuild-work}
sysroot=$lvwork/sysroot
vendor=$integ/evidence/arm-scaler/rinkhals-python/usr
work=$(mktemp -d /tmp/kobra-release-snapshot.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
exec > >(tee "$release/snapshot-verification.log") 2>&1

read -r package < "$release/panel-kit/PKG"
baseline=$here/L17.11-REL-20261203T133506Z.e1k8wc/panel-kit/kobra-ui-20261203T133534323741Z.tar
python3 -B "$here/compare-snapshot-package.py" "$baseline" "$package" "$release/file-by-file.tsv"
mkdir "$work/app"
tar -xf "$package" -C "$work/app"

arm=$work/app/fx_snapshot.so
host=$perf/instant-nav/build/host/fx_snapshot.so
rehearsal=( "$integ/evidence/panel-design-morning-l1711-rel"/rehearsal.*/run/staged/l8-kms/fx_snapshot.so )
sha256sum "$arm" "$host" "${rehearsal[@]}"
readlink -f "${rehearsal[@]}"
file -L "$arm" "$host" "${rehearsal[@]}"
clang-18 --version | head -1
ld.lld-18 --version
for snapshot in "$work/first.so" "$work/second.so"; do
    bash "$here/native/fx_snapshot/build.sh" "$snapshot"
    cmp "$arm" "$snapshot"
done

"${LVGL_CC:-clang-18}" --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 -Wall -Wextra -Werror -fPIC \
    -I "$lvwork/lvgl-src" -I "$perf/fx60-rga/.build" -DLV_CONF_INCLUDE_SIMPLE \
    -c "$perf/fx60-rga/dirty-repair/arm-probe.c" -o "$work/arm-probe.o"
"${LVGL_LD:-ld.lld-18}" -shared -z noexecstack -o "$work/arm-probe.so" "$work/arm-probe.o"
host_stdlib=$(/home/z/.local/kobra-deploy-venv/bin/python3.11 -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')
qemu-arm -cpu cortex-a7 -L "${FX_ARM_RUNTIME_SYSROOT:-/home/z/memory-busybox-sysroot}" \
    -E "LD_LIBRARY_PATH=$vendor/lib:$sysroot/lib:$sysroot/usr/lib" "$vendor/bin/python3.11" -I -B \
    "$here/verify-snapshot-release.py" "$work/app" "$lvwork/stock/lvgl-arm-linux-uclibc.so" "$work/arm-probe.so" "$host_stdlib"
