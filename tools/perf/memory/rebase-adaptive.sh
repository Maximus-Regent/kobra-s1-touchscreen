#!/usr/bin/env bash
set -eu
cd "$(dirname -- "$0")"
source=${1:?Pinned Printmode app}
stage=${2:?Fresh private stage name}
prior=${3:-adaptive-l12}
if [[ -f $source/../SHA256SUMS ]]; then
    (cd "$source" && sha256sum --quiet --check ../SHA256SUMS)
fi
bash stage-adaptive.sh "$source" "$stage"
cp "$prior-base/hero_tint_worker.c" "$stage-base/"
cp "$prior-candidate"/{hero_tint_worker.c,rich_tints.py,memory_budget.py} "$stage-candidate/"
fail=0
for name in main.py hero3d.py thumb_cache.py kms_display.py instant_nav.py; do
    if ! git merge-file -p "$stage-base/$name" "$prior-base/$name" "$prior-candidate/$name" > "$stage-candidate/$name.merge"; then
        printf 'Resolve overlap in %s\n' "$name"
        fail=1
    fi
    mv -f "$stage-candidate/$name.merge" "$stage-candidate/$name"
done
exit "$fail"
