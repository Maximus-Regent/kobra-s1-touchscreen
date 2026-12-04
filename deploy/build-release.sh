#!/usr/bin/env bash
# Run from a clean checkout with app and documentation LFS assets materialized.
set -euo pipefail
export LC_ALL=C
umask 022
binding_dir=${1:?Usage: bash deploy/build-release.sh BINDING_DIR OUTPUT_DIR}
out=$(realpath -m -- "${2:?Usage: bash deploy/build-release.sh BINDING_DIR OUTPUT_DIR}")
app=$(realpath app)
if [[ $out == "$app" || $out == "$app"/* ]]; then
    echo 'Release output must be outside app/.' >&2
    exit 1
fi

app_status=$(git status --porcelain --untracked-files=all --ignored -- app)
if [[ -n $app_status ]]; then
    echo 'Release builds require app/ to match the checkout, without local or ignored files.' >&2
    exit 1
fi
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)
bash scripts/verify.sh

# A fresh output directory keeps the artifact set limited to this build.
mkdir -- "$out"
sh deploy/build-package.sh app --host-path "$binding_dir" --output-dir "$out"

# Match the update package's interpreter, optimization and invalidation mode.
# Stage the source timestamps before compiling because tar normalizes them.
first_install=$(mktemp -d "$out/.first-install.XXXXXX")
trap 'rm -rf -- "$first_install"' EXIT
cp -a app/. "$first_install/"
find "$first_install" -type f -name '*.py' -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
"${KOBRA_PYTHON311:-python3.11}" -I -m compileall -q -o 0 -s "$first_install" \
    --invalidation-mode timestamp "$first_install"
tar --format=ustar --owner=0 --group=0 --numeric-owner --sort=name \
    --mtime="@$SOURCE_DATE_EPOCH" --mode='u=rwX,go=rX' \
    -cf "$out/kobra-ui-first-install.tar" -C "$first_install" .
(
    cd "$out"
    sha256sum kobra-ui-first-install.tar > kobra-ui-first-install.tar.sha256
    sha256sum -c -- ./*.tar.sha256
)
