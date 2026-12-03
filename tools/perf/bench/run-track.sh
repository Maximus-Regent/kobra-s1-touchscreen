#!/usr/bin/env bash
# Stage from WSL, run a guarded panel slot, then collect and clean up.
set -euo pipefail

bench=$(cd "$(dirname "$0")" && pwd)
perf=$(dirname "$bench")
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)

usage() {
    echo 'Usage: bash run-track.sh TRACK SESSION [--ab|--abba] [--baseline] [--external-only|--overhead] [--native-hook] [--wait] [--include PATH] [--check] [scenario options]' >&2
    echo '       bash run-track.sh TRACK --clean' >&2
    exit 2
}

[[ $# -ge 2 ]] || usage
track=$1 session=$2
shift 2
[[ $track =~ ^[a-zA-Z0-9_-]+$ && $track != baseline && $track != panel* ]] || usage
remote=/tmp/$track
disk=/useremain/tmp/$track
prune_empty="python -B -c 'import os, sys
for name in sys.argv[1:]:
    try: os.rmdir(name)
    except OSError: pass' '$remote' '$disk'"
exec 9>"/tmp/kobra-bench-$track.run"
flock -n 9 || { echo "Another WSL invocation is using $track" >&2; exit 75; }

if [[ $session == --clean && $# == 0 ]]; then
    "${ssh_cmd[@]}" "case \$(cat /tmp/panel.lock/owner 2>/dev/null) in '$track '*|'BROKEN $track '*) exit 1;; esac
        for dir in '$disk'/bench-*; do
            test -f \"\$dir/owned-by-bench\" || continue
            test -f \"\$dir/status\" || { echo \"Unconfirmed runner state at \$dir\" >&2; exit 1; }
            rm -rf '$remote'/\"\$(basename \"\$dir\")\" \"\$dir\"
        done
        $prune_empty"
    exit
fi
[[ $session =~ ^[a-zA-Z0-9_-]+$ ]] || usage
runtime=$remote/bench-$session
job=$disk/bench-$session
out=$perf/$track/results/$session
app=$perf/$track
extras=()
scenario=()
config=
instrument=1
mode=single
native=wrapper
overhead=0
check=0
wait_for_panel=0
while (( $# )); do
    case $1 in
        --baseline) app=$perf/baseline; shift ;;
        --external-only) instrument=0; shift ;;
        --ab) mode=ab; shift ;;
        --abba) mode=abba; shift ;;
        --native-hook) native=native; shift ;;
        --overhead) overhead=1; shift ;;
        --check) check=1; shift ;;
        --wait) wait_for_panel=1; shift ;;
        --include)
            [[ $# -ge 2 && $2 =~ ^[a-zA-Z0-9_.-]+(/[a-zA-Z0-9_.-]+)*$ ]] || usage
            case /$2/ in */../*|*/./*|/tools/*|/fonts/*|/cache/*|/main.py/*|/moon.py/*|/perfmon.py/*) usage ;; esac
            extras+=("$2")
            shift 2 ;;
        --scenario-file)
            [[ $# -ge 2 && -f $2 && -z $config ]] || usage
            config=$2
            shift 2 ;;
        -h|--help) python3 -B "$bench/scenarios.py" --help; exit ;;
        --preflight|--validate|--uptime) usage ;;
        *) scenario+=("$1"); shift ;;
    esac
done
if [[ -n $config ]]; then
    python3 -B "$bench/scenarios.py" --validate "${scenario[@]}" --scenario-file "$config"
    scenario+=(--scenario-file "$job/layout.json")
else
    python3 -B "$bench/scenarios.py" --validate "${scenario[@]}"
fi

if [[ $native == native ]]; then
    [[ $app == "$perf/baseline" && $instrument == 1 ]] || usage
    if [[ $mode == single ]]; then
        app=$bench
    elif [[ $mode != ab || $overhead != 1 ]]; then
        usage
    fi
fi
if (( overhead )); then
    [[ $mode == ab && $app == "$perf/baseline" && $instrument == 1 ]] || usage
fi
[[ ! -e $out || $check == 1 ]] || { echo "Local results already exist at $out" >&2; exit 2; }
for file in main.py moon.py "${extras[@]}"; do
    [[ -e $app/$file ]] || { echo "Missing app path: $app/$file" >&2; exit 2; }
done
tools=(bench_app.py bench_host.py fakemoon.py fbprobe.py panel_state.py panel_queue.py panel-run.sh perfmon.py scenarios.py stage.py)
order="run:candidate:$instrument:$native"
if [[ $mode != single ]]; then
    order="A:baseline:$instrument:wrapper B:candidate:$instrument:wrapper"
    if [[ $mode == abba ]]; then
        order+=" B2:candidate:$instrument:wrapper A2:baseline:$instrument:wrapper"
    fi
    if (( overhead )); then order+=" E:baseline:0:wrapper"; fi
    if [[ $native == native ]]; then order+=" hook:hook:1:native"; fi
fi

# Shared track directories may have other tools or assets. Remove only the owned job.
cleanup_allowed=1
cleanup_job() {
    if (( cleanup_allowed )); then
        "${ssh_cmd[@]}" "rm -rf '$runtime' '$job' && $prune_empty"
    fi
}
"${ssh_cmd[@]}" "set -e; test ! -L '$remote'; test ! -L '$disk';
    test ! -e '$runtime'; test ! -e '$job'; mkdir -p '$remote' '$disk';
    mkdir '$runtime' '$job'; touch '$job/owned-by-bench'; mkdir '$runtime/tools'"
trap cleanup_job EXIT
tar -cf - -C "$bench" -- "${tools[@]}" | "${ssh_cmd[@]}" "tar -xf - -C '$runtime/tools'"
tar -cf - -C "$perf/.." -- fakemoon_ws.py moonwire.py | "${ssh_cmd[@]}" "tar -xf - -C '$runtime/tools'"
if [[ -n $config ]]; then "${ssh_cmd[@]}" "cat >'$job/layout.json'" < "$config"; fi

stage_source() {
    local label=$1 source=$2 style=$3 size
    shift 3
    size=$(wc -c "$source/main.py" "$source/moon.py" | awk 'END {print $1}')
    if (( size > 512 * 1024 )); then
        echo "Sources exceed the 512 KiB RAM staging budget for $label" >&2
        exit 2
    fi
    "${ssh_cmd[@]}" "mkdir '$runtime/$label' && ln -s /useremain/home/rinkhals/apps/90-kobra-ui/fonts '$runtime/$label/fonts'"
    tar -cf - -C "$source" main.py moon.py | "${ssh_cmd[@]}" "tar -xf - -C '$runtime/$label'"
    "${ssh_cmd[@]}" "python -B '$runtime/tools/stage.py' '$runtime/$label' '$runtime' '$style'"
    if (( $# )); then
        tar -cf - -C "$source" -- "$@" |
            "${ssh_cmd[@]}" "mkdir '$job/assets-$label' && tar -xf - -C '$job/assets-$label'"
        for file in "$@"; do
            target=$runtime/$label/$file
            "${ssh_cmd[@]}" "mkdir -p '${target%/*}' && ln -s '$job/assets-$label/$file' '$target'"
        done
    fi
}
if [[ $mode != single ]]; then stage_source baseline "$perf/baseline" wrapper; fi
if [[ $mode == ab && $native == native ]]; then
    stage_source hook "$bench" native
    stage_source candidate "$app" wrapper "${extras[@]}"
else
    stage_source candidate "$app" "$native" "${extras[@]}"
fi
# The argument alphabet is constrained by the scenario parser, use POSIX shell quoting on the printer.
arguments=
for arg in "${scenario[@]}"; do arguments+=" '${arg//\'/\'\\\'\'}'"; done

if (( check )); then
    "${ssh_cmd[@]}" "cd '$runtime' && sh -n tools/panel-run.sh &&
        PYTHONPYCACHEPREFIX='$job/pycache' python -m py_compile candidate/*.py tools/*.py &&
        python -B tools/scenarios.py --validate$arguments && python -B tools/fbprobe.py --seconds 1 >/dev/null"
    exit
fi

cooldown="/tmp/kobra-bench-$track.last-slot"
if [[ -f $cooldown ]]; then
    remaining=$(( 180 - $(date +%s) + $(cat "$cooldown") ))
    if (( remaining > 0 && ! wait_for_panel )); then
        echo "Track $track cooldown has ${remaining}s left" >&2
        exit 75
    fi
    while (( remaining > 0 )); do
        pause=$(( remaining < 15 ? remaining : 15 ))
        sleep "$pause"
        remaining=$(( 180 - $(date +%s) + $(cat "$cooldown") ))
    done
fi
if (( wait_for_panel )); then
    "${ssh_cmd[@]}" "python -B '$runtime/tools/panel_queue.py' enqueue '$track'"
    echo "Queued $track for panel slot $session"
fi

while :; do
    cleanup_allowed=0
    "${ssh_cmd[@]}" "cd '$runtime' || exit 2
        rm -f '$job/status'
        nohup sh -c 'sh tools/panel-run.sh \"\$@\"; rc=\$?; echo \"\$rc\" > \"\$1/status\"' sh '$job' '$order'$arguments \
            >'$job/runner.log' 2>&1 </dev/null &"
    failures=0
    while :; do
        if status=$("${ssh_cmd[@]}" "if [ -f '$job/status' ]; then cat '$job/status'; else echo running; fi"); then
            failures=0
        else
            failures=$((failures + 1))
            if (( failures >= 3 )); then
                echo 'Printer is unreachable. The detached runner owns restoration. Tell the lead.' >&2
                exit 1
            fi
        fi
        [[ $status =~ ^[0-9]+$ ]] && break
        sleep 5
    done
    if (( status != 75 || ! wait_for_panel )); then break; fi
    sleep 15
done
"${ssh_cmd[@]}" "cat '$job/runner.log'"
if (( status == 75 )); then cleanup_allowed=1; exit 75; fi
if "${ssh_cmd[@]}" "test -s '$job/owner'"; then
    date +%s > "$cooldown"
fi
mkdir -p "$out"
"${ssh_cmd[@]}" "tar -cf - -C '$job' -- runner.log \$(cd '$job' && ls -d [ABE]* run hook health.tsv restore.log stop.log fake.out fake-posts.log layout.json owner stock.pid 2>/dev/null)" |
    tar -xf - -C "$out"
cleanup_allowed=1
for arm in run A B B2 A2 E hook; do
    if [[ -f $out/$arm/external.json ]]; then
        python3 -B "$bench/summarize.py" "$out/$arm" > "$out/$arm/SUMMARY.md"
    fi
done
if [[ $mode != single && $status == 0 ]]; then
    pairs=("$out/A" "$out/B")
    if [[ $mode == abba ]]; then pairs+=("$out/A2" "$out/B2"); fi
    python3 -B "$bench/compare.py" "${pairs[@]}" | tee "$out/COMPARISON.md"
    if (( overhead )); then
        python3 -B "$bench/compare.py" --allow-instrumentation-change "$out/A" "$out/E" > "$out/OVERHEAD.md"
    fi
fi
echo "Results: $out"
exit "$status"
