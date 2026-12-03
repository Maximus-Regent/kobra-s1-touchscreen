#!/bin/sh
set -eu
exec "${KOBRA_PYTHON311:-python3.11}" -I -B "$(dirname "$0")/package.py" "$@"
