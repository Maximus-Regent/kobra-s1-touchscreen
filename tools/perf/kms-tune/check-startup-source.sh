#!/bin/bash
set -eu
cd "$(dirname "$0")"
grep -n -e finish_boot_player -e attach_display_pipeline -e first.present -e 'def tick' -e KOBRA_BOOT_STAGE l8-base/main.py
sed -n '840,940p;1170,1230p;1400,1450p' l8-base/main.py
head -130 ../startup/host-cold.py
grep -n -e 'class ' -e 'def main' -e DisplayPipeline -e 'def load' -e adapt ../perf-lab/worker.py
