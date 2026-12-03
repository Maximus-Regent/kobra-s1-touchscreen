"""Read-only checks from stockload. Regenerate with tests/sync-stockload-guard.py."""
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener

urlopen = build_opener(ProxyHandler({})).open

def get(path):
    request = Request('http://127.0.0.1:7125' + path, method='GET')
    with urlopen(request, timeout=3) as response:
        return json.load(response)['result']


def query(fields):
    args = '&'.join(quote(key, safe='') + ('=' + value if value else '')
                    for key, value in fields.items())
    return get('/printer/objects/query?' + args)['status']


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def zero(value):
    return type(value) in (int, float) and value == 0


def check_mmu(status, objects):
    mmu = status.get('mmu')
    require(isinstance(mmu, dict), 'ACE activity status unavailable')
    print_state = mmu.get('print_state')
    # Rinkhals publishes "unknown" as the idle MMU print state on GoKlipper.
    # Accept that sentinel only together with the independent printer checks.
    require(print_state in ('unknown', 'initialized', 'ready', 'standby', 'complete', 'cancelled', 'error')
            and mmu.get('is_paused') is False, 'an ACE print or pause may be active')
    require(mmu.get('action') == 'Idle' and mmu.get('operation') == '' and mmu.get('espooler_active') == ''
            and zero(mmu.get('filament_direction')), 'an ACE filament operation is active or unknown')
    # The plugin maps GoKlipper preload/shifting slots to the unknown gate
    # status. An indeterminate slot cannot confirm that the ACE is idle.
    gates = mmu.get('gate_status')
    count = mmu.get('num_gates')
    require(type(count) is int and isinstance(gates, list) and len(gates) == count
            and all(type(gate) is int and gate in (0, 1, 2) for gate in gates),
            'an ACE slot is changing or its state is unknown')

    # Rinkhals may expose only the translated MMU object. Ask for the native
    # object only when listed, since GoKlipper can panic on unavailable objects.
    machine = status.get('mmu_machine')
    if machine is not None:
        count = machine['num_units']
        require(type(count) is int and count >= 0, 'unknown MMU unit count')
        units = {k: v for k, v in machine.items() if k.startswith('unit_')}
        require(all('unit_%d' % i in units for i in range(count)), 'missing MMU unit status')
        for key, unit in units.items():
            require(unit['dryer_status'] == 'stop' and zero(unit['dryer_target_temp'])
                    and zero(unit.get('dryer_remaining', 0)),
                    '%s dryer is active or unknown' % key)
    elif 'mmu_machine' in objects:
        raise ValueError('missing MMU machine status')

    if 'filament_hub' in objects:
        raw = status['filament_hub']
        require(raw.get('ext_spool_status') in ('ready', 'empty', 'runout')
                and zero(raw.get('cutter_state')), 'the external spool or cutter may be active')
        hubs = raw['filament_hubs']
        require(hubs is None or isinstance(hubs, list), 'unknown filament hub state')
        for hub in hubs or ():
            require(hub.get('status') == 'ready' and isinstance(hub.get('slots'), list)
                    and all(slot.get('status') in ('ready', 'empty', 'runout') for slot in hub['slots']),
                    'a filament hub operation is active or unknown')
            dryer = hub['dryer_status']
            require(dryer['status'] == 'stop' and zero(dryer['target_temp'])
                    and zero(dryer.get('remaining_time', 0)) and zero(dryer.get('remain_time', 0)),
                    'filament hub dryer is active or unknown')
        if machine is not None:
            require(len(hubs or ()) == count, 'MMU and filament hub status disagree')
    else:
        # On Kobra S1, require an explicit MMU status even if discovery is
        # incomplete. An advertised count of zero is valid for an unplugged ACE.
        require(machine is not None, 'ACE dryer status unavailable')


def preflight(*, states=('standby',), minimum_kib=None, retirement=False):
    queue = get('/server/job_queue/status')
    require(queue['queue_state'] in ('ready', 'paused') and queue['queued_jobs'] == [],
            'queue is active or unknown')
    objects = get('/printer/objects/list')['objects']
    require(isinstance(objects, list), 'printer objects unavailable')
    fields = {'print_stats': 'state', 'idle_timeout': 'state', 'webhooks': 'state',
              'mmu': 'action,operation,is_paused,print_state,espooler_active,filament_direction,gate_status,num_gates',
              'mmu_machine': ''}
    if 'filament_hub' in objects:
        fields['filament_hub'] = ''
    if not retirement:
        require('heaters' in objects, 'heater discovery unavailable')
        discovery = query({'heaters': 'available_heaters'})['heaters']
        heaters = discovery['available_heaters']
        require(isinstance(heaters, list) and {'extruder', 'heater_bed'} <= set(heaters),
                'printer heaters unavailable')
        fields.update(dict.fromkeys(heaters, 'target'))
        fields.update(extruder='target,temperature', heater_bed='target,temperature')
        fields['heaters'] = 'available_heaters'
    status = query(fields)
    state = status['print_stats']['state']
    require(state in states, 'print state is %s' % state)
    require(status['idle_timeout']['state'].lower() in ('idle', 'ready', 'standby'),
            'idle timeout is active or unknown')
    require(status['webhooks']['state'] == 'ready', 'Klipper state unavailable')
    if not retirement:
        require(status['heaters'] == discovery, 'printer heater discovery changed')
        for heater in heaters:
            require(zero(status[heater]['target']), '%s target is active or unknown' % heater)
        for heater, limit in (('extruder', 50), ('heater_bed', 45)):
            temperature = status[heater].get('temperature')
            require(type(temperature) in (int, float) and 0 <= temperature < float('inf'),
                    '%s temperature is unavailable' % heater)
            require(temperature < limit, 'Cooling down — try again in a few minutes.')
    check_mmu(status, objects)
    if minimum_kib is not None:
        mem = Path('/proc/meminfo').read_text().splitlines()
        available = next(int(line.split()[1]) for line in mem if line.startswith('MemAvailable:'))
        require(available > minimum_kib, 'MemAvailable is %d KiB' % available)
    return 'print=%s queue empty, ACE idle' % state + ('' if retirement else ', heaters off and cool')
