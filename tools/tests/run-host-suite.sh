#!/usr/bin/env bash
# Run the host regression suite and keep per-check logs and image evidence.
set -euo pipefail
smoke=0
if [[ ${1:-} == --smoke ]]; then
    smoke=1
    shift
fi
if (($#)) && [[ $# != 2 || $1 != --baseline || -z $2 ]]; then
    echo "Usage: $0 [--smoke] [--baseline GIT_REF]" >&2
    exit 2
fi
screen_args=("$@")
if ((smoke && $# == 0)); then
    screen_args=(--smoke)
fi
cd "$(dirname "$0")/../.."

export PYTHON=${PYTHON:-python3}
: "${KOBRA_HOST_LVGL:?Set KOBRA_HOST_LVGL to the directory containing the host lvgl package}"
export KOBRA_HERO_CODEC_LIB=${KOBRA_HERO_CODEC_LIB:-$PWD/native/hero_codec/build/libhero_codec.so}

if [[ ! -d $KOBRA_HOST_LVGL/lvgl ]]; then
    echo "Missing host LVGL package in $KOBRA_HOST_LVGL" >&2
    exit 2
fi
if [[ ! -r $KOBRA_HERO_CODEC_LIB ]]; then
    echo "Missing host hero codec. Run bash native/hero_codec/build.sh --host-only" >&2
    exit 2
fi

# Child processes can change directories.
export KOBRA_HOST_LVGL=$(realpath "$KOBRA_HOST_LVGL")
export KOBRA_HERO_CODEC_LIB=$(realpath "$KOBRA_HERO_CODEC_LIB")

if ((!smoke)); then
    : "${KOBRA_HOST_SWSCALE:?Set KOBRA_HOST_SWSCALE to the directory containing the host FFmpeg libraries}"
    if [[ ! -r $KOBRA_HOST_SWSCALE/libswscale.so.6 || ! -r $KOBRA_HOST_SWSCALE/libavutil.so.57 ]]; then
        echo "Missing libswscale.so.6 or libavutil.so.57 in $KOBRA_HOST_SWSCALE" >&2
        exit 2
    fi
    export KOBRA_HOST_SWSCALE=$(realpath "$KOBRA_HOST_SWSCALE")
fi

out=$(mktemp -d "${TMPDIR:-/tmp}/kobra-host-suite.XXXXXX")
out=$(realpath "$out")
echo "Host suite logs and captures at $out"
SECONDS=0
pass=0
skip=0
failed=()

run() {
    local name=$1 start=$SECONDS status
    shift
    printf 'Running %s\n' "$name"
    if timeout --kill-after=5s 300s "$@" > "$out/$name.log" 2>&1; then
        if grep '^SKIP ' "$out/$name.log"; then
            skip=$((skip + 1))
            printf 'SKIP %-25s %4ss\n' "$name" "$((SECONDS - start))"
        else
            pass=$((pass + 1))
            printf 'PASS %-25s %4ss\n' "$name" "$((SECONDS - start))"
        fi
    else
        status=$?
        failed+=("$name")
        printf 'FAIL %-25s %4ss (exit %s)\n' "$name" "$((SECONDS - start))" "$status"
        tail -n 15 "$out/$name.log"
    fi
}

check() {
    local name=$1
    shift
    run "$name" "$PYTHON" -B "tools/tests/check-$name.py" "$@"
}

# The workflow already runs verification and the LVGL-free checks.
if ((!smoke)); then
    run verify bash scripts/verify.sh
    ux_path="$PWD/app:$KOBRA_HOST_LVGL"
    run ux-fix1 env PYTHONPATH="$ux_path" "$PYTHON" -B tools/ux/ux-fix1/test_ux.py
    run ux-fix2 env PYTHONPATH="$ux_path" "$PYTHON" -B -m unittest discover -s tools/ux/ux-fix2
    check live-status
    check stock-watch
    check home-pack
    check native-transitions
    check native-press
fi
check growth-deadline all
check wake-boot all
check boot-handoff
check command-feedback
run command-feedback-rapid "$PYTHON" -B tools/tests/check-command-feedback.py --rapid
run command-feedback-reconnect "$PYTHON" -B tools/tests/check-command-feedback.py --reconnect
check controls-layout
check tune-feedback
check runout-resume
check moon-fuzz
check start-review
check live-type
check live-print-host
check surface-motion
check hero-scrub
run home-display "$PYTHON" -B tools/design3d/integ3d/home/check-display.py
run home-hero-colour "$PYTHON" -B tools/tests/check-home-hero.py colour
run home-hero-wake "$PYTHON" -B tools/tests/check-home-hero.py wake
run home-hero-print "$PYTHON" -B tools/tests/check-home-hero.py print
run home-hero-start "$PYTHON" -B tools/tests/check-home-hero.py start
run home-hero-start-cancel "$PYTHON" -B tools/tests/check-home-hero.py start-cancel
check ace-pack
check spool-pixels
if ((!smoke)); then
    run thumbnails env LD_LIBRARY_PATH="$KOBRA_HOST_SWSCALE${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
        "$PYTHON" -B tools/tests/check-thumbnails.py app "$out/thumbnails" --repeats 4
fi
check memory-cache-shed
check lvgl-refs
check scroll
check press-frame
check screens-layout
check controls-layout
run screens "$PYTHON" -B tools/tests/screens.py --output "$out/screens" "${screen_args[@]}"
if ((smoke)); then
    cat "$out/screens.log"
fi

printf '\n%s passed, %s skipped, %s failed in %ss. Logs at %s\n' "$pass" "$skip" "${#failed[@]}" "$SECONDS" "$out"
if ((${#failed[@]})); then
    printf 'Failed checks: %s\n' "${failed[*]}"
    exit 1
fi
