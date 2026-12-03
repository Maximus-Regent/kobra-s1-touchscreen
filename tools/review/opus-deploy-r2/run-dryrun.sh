#!/bin/bash
set -u
export KOBRA_PYTHON311=$HOME/.local/kobra-deploy-venv/bin/python3.11
cd /home/z/kobra
start=$(date +%s)
timeout 1500 "$KOBRA_PYTHON311" -B scratch/deploy/dry-run.py > scratch/review/opus-deploy-r2/dryrun.out 2>&1
echo "rc=$? elapsed=$(( $(date +%s) - start ))s" >> scratch/review/opus-deploy-r2/dryrun.out
