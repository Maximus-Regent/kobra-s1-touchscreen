#!/bin/sh
# Run inside the panel hold, passing the staged UI child PID from the runner.
# Invoke "PID rich" before the trigger, and "PID lean" on confirmed LEAN shed.
set -eu

pid=${1:?staged UI child PID required}
case "$pid" in ''|*[!0-9]*|0) exit 2;; esac
proc=/proc/$pid
identity() {
    awk '{ sub(/^.*\) /, ""); print $20 }' "$proc/stat"
}
start=$(identity)
[ -n "$start" ]
if [ -n "${3:-}" ] && [ "$start" != "$3" ]; then
    printf '%s\n' 'UI process start time changed' >&2
    exit 1
fi

sample() {
    [ "$(identity)" = "$start" ] || return 1
    # Stage the small textual report in the subshell so simultaneous reports
    # cannot interleave. Never open another process or any system-wide counters.
    report=$(
        cat "$proc/smaps_rollup"
        awk '
            function rank(    i,j) {
                if (mapping == "" || rss == 0) return
                for (i=1; i<=12; i++) if (rss > ranked[i]) {
                    for (j=12; j>i; j--) {
                        ranked[j]=ranked[j-1]; row[j]=row[j-1]
                    }
                    ranked[i]=rss
                    row[i]=sprintf("rss=%d pss=%d private=%d shared=%d anon=%d size=%d %s",
                                   rss,pss,private_kib,shared_kib,anon,size,mapping)
                    break
                }
            }
            /^[0-9a-f]+-[0-9a-f]+ / {
                rank()
                mapping=$0; rss=pss=private_kib=shared_kib=anon=size=0
            }
            $1=="Size:" { size=$2 }
            $1=="Rss:" { rss=$2 }
            $1=="Pss:" { pss=$2 }
            $1~/^Private_(Clean|Dirty):$/ { private_kib+=$2 }
            $1~/^Shared_(Clean|Dirty):$/ { shared_kib+=$2 }
            $1=="Anonymous:" { anon=$2 }
            END {
                rank()
                print "Top mappings (KiB)"
                for (i=1; i<=12 && i in row; i++) print row[i]
            }
        ' "$proc/smaps"
    )
    [ "$(identity)" = "$start" ] || return 1
    printf 'state=%s pid=%s start_ticks=%s\n%s\n' "$1" "$pid" "$start" "$report"
}

case "${2:-}" in
    rich) sample grown-rich;;
    lean-fast) sample lean-plus-0.5s;;
    lean-settled) sample lean-plus-3s;;
    lean)
        (
            usleep 500000 2>/dev/null ||
                busybox usleep 500000 2>/dev/null ||
                "${KOBRA_PROBE_PYTHON:-python3}" -c 'import time; time.sleep(0.5)' 2>/dev/null ||
                python -c 'import time; time.sleep(0.5)'
            sample lean-plus-0.5s
        ) &
        fast=$!
        (sleep 3; sample lean-plus-3s) &
        settled=$!
        wait "$fast"
        wait "$settled"
        ;;
    *) printf 'Usage: %s PID rich|lean|lean-fast|lean-settled [expected-start-ticks]\n' "$0" >&2; exit 2;;
esac
