#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python3 -B build_icons.py
python3 -B build_spools.py
python3 -B test_pack.py
