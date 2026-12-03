#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
prefix=$(realpath -- "${1:?Pass the verified post-FX60 app directory}")
work=$(mktemp -d /tmp/printmode.XXXXXX)
printf 'Host staging directory %s\n' "$work"

if [[ -f "$prefix/../SHA256SUMS" ]]; then
    (cd "$prefix" && sha256sum --quiet -c ../SHA256SUMS)
fi
mkdir "$work/stage" "$work/unpacked"
cp -a "$prefix" "$work/base"
if [[ ${2:-} == provisional ]]; then
    patch --batch -s --fuzz=0 -p1 -d "$work/base" < ../memory/PATCH-BUDGET-L11.diff
    for layer in PATCH-INTEG.diff PATCH-INTEG-DELTA.diff PATCH-INTEG-FIXES-DELTA.diff; do
        patch --batch -s --fuzz=0 -p1 -d "$work/base" < "../fx60-rga/.build/shipping-l11-export/$layer"
    done
elif [[ -n ${2:-} ]]; then
    fx=$2
    if [[ $fx != memory-only ]]; then
        if [[ $fx == l12 ]]; then
            fx=../fx60-rga/.build/shipping-l12-export
        fi
        if [[ -f $fx/SHA256SUMS ]]; then
            (cd "$fx" && sha256sum --quiet -c SHA256SUMS)
        elif [[ -f $fx/PATCH-SHA256SUMS ]]; then
            (cd "$fx" && sha256sum --quiet -c PATCH-SHA256SUMS)
        fi
        for layer in PATCH-INTEG.diff PATCH-INTEG-DELTA.diff PATCH-INTEG-FIXES-DELTA.diff; do
            patch --batch -s --fuzz=0 -p1 -d "$work/base" < "$fx/$layer"
        done
    fi
    patch --batch -s --fuzz=0 -p1 -d "$work/base" < ../memory/PATCH-BUDGET-L11-FX.diff
    if [[ $# -ge 3 ]]; then
        patch --batch -s --fuzz=0 -p1 -d "$work/base" < "$3"
    fi
fi
(
    cd "$work/base"
    find . -type f -print0 | sort -z | xargs -0 sha256sum
) > "$work/BASE-SHA256SUMS"
python3 -I build_printmode.py "$work/base" "$work/revised"
diff_file() {
    diff -u --label "$3" --label "$4" "$1" "$2" || [[ $? == 1 ]]
}
{
    for file in main.py moon.py ui_priority.py instant_nav.py hero3d.py heap_trim.py thumb_cache.py touch_gesture.py; do
        diff_file "$work/base/$file" "$work/revised/$file" "a/$file" "b/$file"
    done
    diff_file /dev/null "$work/revised/printmode.py" /dev/null b/printmode.py
} > "$work/PATCH-PRINTMODE.diff"

cp -a "$work/base" "$work/stage/app"
patch --batch -s --fuzz=0 -p1 -d "$work/stage/app" < "$work/PATCH-PRINTMODE.diff"
diff -qr "$work/revised" "$work/stage/app"
mkdir "$work/stage/tools"
cp ../../{fakemoon,fakemoon_ws}.py live_fixture.py nice_host_display.py "$work/stage/tools/"
mkdir "$work/stage/tools/artifacts"
cc -O3 -fPIC -shared -o "$work/stage/tools/artifacts/ui_transition.so" "$work/base/ui_transition_rows.c"
cp check_printmode.py "$work/stage/"
tar -C "$work/stage" -czf "$work/test-app.tgz" .
tar -C "$work/unpacked" -xzf "$work/test-app.tgz"
sha256sum "$work/BASE-SHA256SUMS" "$work/PATCH-PRINTMODE.diff" "$work/test-app.tgz"
