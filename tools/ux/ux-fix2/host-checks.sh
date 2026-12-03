#!/bin/bash
set -uo pipefail
cd /home/z/kobra
root=$PWD/scratch/ux-fix2
phase=$1
app=$2
shift 2
export PYTHONDONTWRITEBYTECODE=1
export KOBRA_MOONRAKER=http://127.0.0.1:9
export INTEG_ART_APP="$app" FX_REPAIR_REVISION=r4 KOBRA_HERO_TINT_WORKER=0
export KOBRA_HERO_DISPLAY_LIB="$PWD/scratch/integ/evidence/art-r41/libhero_display-host.so"
export FX_REPAIR_RESULTS="$root/logs/$phase"
export UX2_BOOT_OUT="$root/shots/boot-$phase" UX2_APP="$app"
mkdir -p "$FX_REPAIR_RESULTS" "$UX2_BOOT_OUT"
venv=/home/z/venv-design/bin/python
while (($#)); do
    check=$1
    shift
    case "$check" in
        boot)
            cmd=("$venv" -B "$root/work/check-boot.py");;
        ux1)
            export PYTHONPATH="$app:/home/z/design-host/pylv"
            cmd=("$venv" -B scratch/ux-fix1/test_ux.py -v);;
        tint-native)
            export PYTHONPATH="$app:/home/z/design-host/pylv"
            cmd=("$venv" -B scratch/design3d/integ3d/home/check-tint-native.py
                 "$app/hero/kobra_printer" "$FX_REPAIR_RESULTS/tint-native.json"
                 --host "$PWD/scratch/integ/evidence/art-r41/hero_tint_worker-host");;
        cadence)
            cmd=(bash scratch/integ/evidence/art-r41-l179/replay-art.sh cadence native 4);;
        idle-static)
            cmd=(bash scratch/integ/evidence/art-r41-l179/replay-art.sh idle-static 65);;
        *)
            cmd=(bash scratch/integ/evidence/art-r41-l179/replay-art.sh "$check");;
    esac
    timeout 240 "${cmd[@]}" > "$FX_REPAIR_RESULTS/$check.runner.log" 2>&1
    printf '%s %s\n' "$?" "$check"
done
