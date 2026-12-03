#!/bin/bash
# sheets.sh NAME FILE... (pairs separated by --)
cd /home/z/kobra/scratch/review/fable-walk2
args=(); 
flush() { [ ${#args[@]} -gt 1 ] && /home/z/venv-design/bin/python harness/sheet.py "${args[@]}"; args=(); }
for a in "$@"; do if [ "$a" = -- ]; then flush; else args+=("$a"); fi; done; flush
