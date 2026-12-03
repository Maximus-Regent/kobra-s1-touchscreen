#!/bin/sh
set -eu
exec "${KOBRA_PYTHON:-python}" -I -B "$(dirname "$0")/transaction.py" rollback "$@"
