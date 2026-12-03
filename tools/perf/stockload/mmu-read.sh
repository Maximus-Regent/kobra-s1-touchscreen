#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'python -' <<'PY'
import json
from urllib.request import urlopen

def get(path):
    with urlopen('http://127.0.0.1:7125' + path, timeout=3) as response:
        return json.load(response)['result']

objects = get('/printer/objects/list')['objects']
fields = ('action', 'operation', 'is_paused', 'print_state', 'espooler_active',
          'filament_direction', 'gate_status', 'num_gates')
status = get('/printer/objects/query?print_stats=state&idle_timeout=state'
             '&mmu=' + ','.join(fields) + '&mmu_machine=num_units')['status']
print(json.dumps({'print': status.get('print_stats'), 'idle': status.get('idle_timeout'),
                  'mmu': status.get('mmu'), 'mmu_units': status.get('mmu_machine', {}).get('num_units'),
                  'raw_filament_hub_listed': 'filament_hub' in objects}))
PY
