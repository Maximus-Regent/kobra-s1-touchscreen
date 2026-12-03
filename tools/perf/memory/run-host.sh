#!/usr/bin/env bash
set -euo pipefail
track=$(cd -- "$(dirname -- "$0")" && pwd)
app=$1
shift
runtime=$(mktemp -d /home/z/memory-fixture.XXXXXX)
proxy=
cleanup() {
    if [[ -n $proxy ]]; then
        kill "$proxy" 2>/dev/null || true
        wait "$proxy" 2>/dev/null || true
    fi
    if [[ -n ${KOBRA_MEMORY_OUTPUT:-} && -f $runtime/app.log ]]; then
        cp "$runtime/app.log" "${KOBRA_MEMORY_OUTPUT%.jsonl}.app.log"
    fi
    rm -f -- "$runtime"/{capture.json,capture.next,posts.log,gcodes,fixture.py,app.log,app.log.1}
    if [[ -d $runtime/thumbnail-pixels ]]; then
        rmdir -- "$runtime/thumbnail-pixels"
    fi
    if [[ -d $runtime/cache ]]; then
        rm -r -- "$runtime/cache"
    fi
    rmdir -- "$runtime"
}
trap cleanup EXIT
ln -s /home/z/design-host/r4/gcodes "$runtime/gcodes"
printf '{}\n' > "$runtime/capture.json"
fixture_host=${KOBRA_MEMORY_HOST:-127.0.0.82}
export KOBRA_CAPTURE_DIR=$runtime KOBRA_MOONRAKER=http://$fixture_host:7199
export no_proxy=$fixture_host
export KOBRA_DIM_AFTER=900 PYTHONDONTWRITEBYTECODE=1
export TZ=EST5EDT,M3.2.0,M11.1.0
sed -e "s/'width': 512, 'height': 512/'width': 320, 'height': 320/" \
    -e "s/'127\.0\.0\.1'/'$fixture_host'/" \
    -e 's/^        original_tick(app)$/        return original_tick(app)/' \
    /home/z/kobra/scratch/design/tools/r4_fixture.py > "$runtime/fixture.py"
python3 "$runtime/fixture.py" proxy &
proxy=$!
sleep .3
kill -0 "$proxy"
if [[ -n ${KOBRA_MEMORY_OUTPUT:-} ]]; then
    exec > "$KOBRA_MEMORY_OUTPUT" 2> "${KOBRA_MEMORY_OUTPUT%.jsonl}.stderr"
fi
/home/z/venv-design/bin/python ${KOBRA_PYTHON_FLAGS:-} "$track/host_memory.py" "$app" "$@"
