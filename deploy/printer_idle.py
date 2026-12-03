"""Read-only adaptation of stockload/retirement/app/reboot_guard.py."""
import http.client
import json
from urllib.parse import quote

from tree import require


def get(path):
    connection = http.client.HTTPConnection('127.0.0.1', 7125, timeout=3)
    try:
        connection.request('GET', path)
        response = connection.getresponse()
        require(response.status == 200, f'Moonraker returned HTTP {response.status}')
        return json.loads(response.read(65536))['result']
    finally:
        connection.close()


def query(fields):
    args = '&'.join(quote(key, safe='') + ('=' + value if value else '')
                    for key, value in fields.items())
    return get('/printer/objects/query?' + args)['status']


def zero(value):
    return type(value) in (int, float) and value == 0


def check_dryers(status, objects):
    machine = status.get('mmu_machine')
    if machine is not None:
        count = machine['num_units']
        require(type(count) is int and count >= 0, 'Unknown MMU unit count')
        units = {k: v for k, v in machine.items() if k.startswith('unit_')}
        require(all(f'unit_{i}' in units for i in range(count)), 'Missing MMU unit status')
        for key, unit in units.items():
            require(unit['dryer_status'] == 'stop' and zero(unit['dryer_target_temp']),
                    f'{key} dryer is active or unknown')
    elif 'mmu_machine' in objects:
        raise RuntimeError('Missing MMU machine status')
    if 'filament_hub' in objects:
        hubs = status['filament_hub']['filament_hubs']
        require(hubs is None or isinstance(hubs, list), 'Unknown filament hub state')
        for hub in hubs or ():
            dryer = hub['dryer_status']
            require(dryer['status'] == 'stop' and zero(dryer['target_temp']),
                    'Filament hub dryer is active or unknown')
        if machine is not None:
            require(len(hubs or ()) == count, 'MMU and filament hub status disagree')
    else:
        require(machine is not None, 'ACE dryer status unavailable')


def preflight(restoring):
    queue = get('/server/job_queue/status')
    require(queue['queue_state'] in ('ready', 'paused') and queue['queued_jobs'] == [],
            'Print queue is active or unknown')
    objects = get('/printer/objects/list')['objects']
    require(isinstance(objects, list) and 'heaters' in objects, 'Heater discovery unavailable')
    heaters = query({'heaters': 'available_heaters'})['heaters']['available_heaters']
    require(isinstance(heaters, list) and {'extruder', 'heater_bed'} <= set(heaters),
            'Printer heaters unavailable')
    fields = {'print_stats': 'state', 'idle_timeout': 'state', 'webhooks': 'state', 'mmu_machine': ''}
    if 'filament_hub' in objects:
        fields['filament_hub'] = ''
    fields.update(dict.fromkeys(heaters, 'target'))
    status = query(fields)
    state = status['print_stats']['state']
    allowed = ('standby', 'complete', 'cancelled', 'error') if restoring else ('standby',)
    require(state in allowed, f'Print state is {state}')
    require(status['idle_timeout']['state'].lower() in ('idle', 'ready', 'standby'),
            'Idle timeout is active or unknown')
    require(status['webhooks']['state'] == 'ready', 'Klipper state unavailable')
    for heater in heaters:
        require(zero(status[heater]['target']), f'{heater} target is active or unknown')
    check_dryers(status, objects)

