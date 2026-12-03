"""Deterministic mid-print telemetry for the host and printer fake servers."""
import math
from urllib.parse import parse_qsl, urlsplit

PRINT_CADENCE_S = 0.25
FILENAME = 'Calibration bracket.gcode'
ESTIMATED_S = 2460
TOTAL_LAYERS = 180


def status_snapshot(elapsed_s):
    # Start well beyond warmup. A sample is shared by HTTP and WS for each 250 ms slot.
    t = int(max(0, elapsed_s) / PRINT_CADENCE_S) * PRINT_CADENCE_S
    duration = 776 + t
    # Extrusion speed varies with the toolpath. Keep byte progress monotonic.
    progress = min(1.0, (duration + 1.8 * math.sin(t / 5)) / ESTIMATED_S)
    layer = min(TOTAL_LAYERS, 1 + int(duration * TOTAL_LAYERS / ESTIMATED_S))
    gate = (int(t // 53) + int(t // 107)) % 3
    speed = 0.95 if int(t // 71) % 2 else 1.0
    part_fan = (0.68, 0.82, 0.76)[int(t // 12) % 3]
    return {
        'webhooks': {'state': 'ready'},
        'idle_timeout': {'state': 'Printing' if progress < 1.0 else 'Idle'},
        'heaters': {'available_heaters': ['extruder', 'heater_bed']},
        'print_stats': {'state': 'complete' if progress == 1.0 else 'printing',
                        'filename': FILENAME, 'print_duration': duration, 'total_duration': duration + 69,
                        'filament_used': round(progress * 3500, 1), 'message': '',
                        'info': {'current_layer': layer, 'total_layer': TOTAL_LAYERS}},
        'virtual_sdcard': {'progress': progress, 'is_active': progress < 1.0},
        'display_status': {'progress': progress},
        'extruder': {'temperature': round(221 + .76 * math.sin(t / 1.8) + .12 * math.sin(t * 11), 2),
                     'target': 221},
        'heater_bed': {'temperature': round(59.8 + .43 * math.sin(t / 8.4) + .07 * math.sin(t * 7), 2),
                       'target': 60},
        'fan': {'speed': part_fan, 'rpm': round(4840 * part_fan + 30 * math.sin(t * 5))},
        'fan_generic chamber_fan': {'speed': 0.38},
        'fan_generic exhaust_fan': {'speed': 0.51 if part_fan > 0.8 else 0.4},
        'gcode_move': {'speed_factor': speed},
        'toolhead': {'homed_axes': 'xyz'},
        'mmu': {'num_gates': 4, 'gate': gate, 'ttg_map': [0, 1, 2, 3],
                'gate_status': [1, 1, 1, 0], 'gate_material': ['PLA', 'PLA', 'PLA', ''],
                'gate_color': ['5479e6', 'bc76d6', 'f5f5f5', '343434'], 'reason_for_pause': ''},
        'mmu_machine': {'unit_0': {'dryer_status': 'start', 'dryer_target_temp': 45,
                                  'dryer_temp': round(44.8 + .3 * math.sin(t / 5), 2),
                                  'dryer_remaining': max(0, 3200 - int(t))}},
    }


def select(status, objects):
    """Moonraker object filters apply to first-level fields, including nested info as one field."""
    return {name: {key: value for key, value in status[name].items() if fields is None or key in fields}
            for name, fields in objects.items() if name in status}


def changes(previous, current):
    delta = {}
    for name, fields in current.items():
        old = previous.get(name, {})
        changed = {key: value for key, value in fields.items() if key not in old or old[key] != value}
        if changed:
            delta[name] = changed
    return delta


def http_result(path, elapsed_s, eventtime):
    """Return the synthetic payload for a supported GET, or None for an unsupported path."""
    url = urlsplit(path)
    if url.scheme or url.netloc:
        return None
    params = dict(parse_qsl(url.query, keep_blank_values=True))
    if url.path == '/printer/objects/query':
        objects = {name: fields.split(',') if fields else None for name, fields in params.items()}
        status = status_snapshot(elapsed_s)
        return {'status': select(status, objects), 'eventtime': eventtime}
    if url.path == '/server/files/metadata' and params.get('filename') == FILENAME:
        return {'estimated_time': ESTIMATED_S, 'layer_count': TOTAL_LAYERS, 'filament_type': 'PLA',
                'filament_weight_total': 27.0, 'filament_colors': ['5479e6', 'bc76d6', 'f5f5f5'],
                'referenced_tools': [0, 1, 2], 'thumbnails': []}
    if url.path == '/server/files/list':
        return [{'path': FILENAME, 'modified': 1790000000, 'size': 1240000}]
    if url.path == '/server/history/list':
        return {'count': 0, 'jobs': []}
    if url.path == '/machine/device_power/devices':
        return {'devices': [{'device': 'chamber_light', 'status': 'off'}]}
    if url.path == '/server/info':
        return {'klippy_state': 'ready', 'klippy_connected': True}
    return None
