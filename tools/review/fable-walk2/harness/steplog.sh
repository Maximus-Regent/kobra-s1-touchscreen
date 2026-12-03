#!/bin/bash
/home/z/venv-design/bin/python /home/z/kobra/scratch/review/fable-walk2/harness/steplog.py
cd /home/z/kobra/scratch/review/fable-walk2 && ls step-*.png | wc -l && grep -c '' STEPLOG.md && grep -rn '192\.168\|ssh \|7125\|password\|token' STEPLOG.md log-*.txt harness/*.py harness/*.sh | grep -v '192.168.1.42' | head
