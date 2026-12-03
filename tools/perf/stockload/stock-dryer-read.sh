#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'python -' <<'PY'
import json
import urllib.request

with urllib.request.urlopen('http://127.0.0.1:7125/printer/objects/query?mmu_machine=unit_0&print_stats=state', timeout=4) as response:
    state = json.load(response)['result']['status']
unit = state.get('mmu_machine', {}).get('unit_0', {})
print('Print state', state.get('print_stats', {}).get('state'))
print({key: value for key, value in unit.items() if 'dry' in key.lower()})
PY
