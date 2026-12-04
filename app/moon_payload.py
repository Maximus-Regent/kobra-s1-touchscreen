"""Normalize untrusted Moonraker values before publishing them to the UI."""
import math
import re


PRINT_STATES = ('standby', 'printing', 'paused', 'complete', 'cancelled', 'error')
MAX_GATES = 16
MAX_TOOLS = 32
MAX_DURATION = 31 * 86400
MAX_MESSAGE_TEXT = 4096


def mapping(value):
    return value if isinstance(value, dict) else {}


def array(value):
    return value if isinstance(value, list) else ()


def text(value, limit=MAX_MESSAGE_TEXT):
    if not isinstance(value, str):
        return None
    return value[:limit].replace('\0', '\ufffd').encode('utf-8', 'replace').decode('utf-8')


def path(value):
    if not isinstance(value, str) or not value or len(value) > 4095 or '\0' in value:
        return None
    try:
        encoded = value.encode('utf-8')
    except UnicodeError:
        return None
    if len(encoded) <= 4095 and all(part not in (b'', b'.', b'..') and len(part) <= 255
                                    for part in encoded.split(b'/')):
        return value
    return None


def number(value):
    if type(value) not in (int, float, str):
        return None
    if isinstance(value, str) and len(value) > 32:
        return None
    try:
        value = float(value)
    except (ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def bounded(value, low, high):
    value = number(value)
    return max(low, min(high, value)) if value is not None else None


def integer(value, low, high):
    return value if type(value) is int and low <= value <= high else None


def pause_text(value):
    if value is None:
        return ''
    return text(value) if isinstance(value, str) and len(value) <= MAX_MESSAGE_TEXT else None


def _indices(value, low, high):
    return [integer(entry, low, high) for entry in array(value)[:MAX_GATES]]


def _tool_map(value):
    slots = _indices(value, -1, MAX_GATES - 1)
    return [] if None in slots else slots


def _dryer(value):
    return {'dryer_status': text(value.get('dryer_status'), 32),
            'dryer_temp': bounded(value.get('dryer_temp'), 0, 100),
            'dryer_target_temp': bounded(value.get('dryer_target_temp'), 0, 100),
            'dryer_remaining': bounded(value.get('dryer_remaining'), 0, MAX_DURATION)}


def _layers(value):
    return {name: integer(value.get(name), 0, 1_000_000) for name in ('current_layer', 'total_layer')}


def _heater_names(value):
    if (isinstance(value, list) and len(value) <= 32 and
            all(isinstance(name, str) and len(name) <= 80 and
                re.fullmatch(r'extruder\d*|heater_bed|heater_generic [\w-]+', name) for name in value)):
        return value
    return None


_STATUS_FIELDS = {
    'print_stats': {'state': lambda v: text(v, 32), 'filename': lambda v: '' if v == '' else path(v),
                    'message': pause_text,
                    'print_duration': lambda v: bounded(v, 0, MAX_DURATION),
                    'info': lambda v: _layers(mapping(v))},
    'webhooks': {'state': lambda v: text(v, 32), 'state_message': text},
    'idle_timeout': {'state': lambda v: text(v, 32)},
    'heaters': {'available_heaters': _heater_names},
    'virtual_sdcard': {'progress': lambda v: bounded(v, 0, 1)},
    'display_status': {'progress': lambda v: bounded(v, 0, 1)},
    'fan': {'speed': lambda v: bounded(v, 0, 1)},
    'gcode_move': {'speed_factor': lambda v: bounded(v, 0, 5)},
    'toolhead': {'homed_axes': lambda v: ''.join(c for c in 'xyz' if c in (text(v, 8) or ''))},
    'mmu': {'action': lambda v: text(v, 48),
            'filament': lambda v: text(v, 32), 'gate': lambda v: integer(v, -1, MAX_GATES - 1),
            'num_gates': lambda v: integer(v, 1, MAX_GATES),
            'gate_status': lambda v: _indices(v, -1, 2),
            'gate_color': lambda v: [text(c, 16) for c in array(v)[:MAX_GATES]],
            'gate_material': lambda v: [text(m, 32) for m in array(v)[:MAX_GATES]],
            'ttg_map': _tool_map,
            'reason_for_pause': pause_text},
    'mmu_machine': {'unit_0': lambda v: _dryer(mapping(v))},
}


def status_field(obj, key, value):
    if key in ('temperature', 'target'):
        ceiling = 120 if obj == 'heater_bed' else 350
        return bounded(value, 0, ceiling)
    return _STATUS_FIELDS[obj][key](value)


def status_is_fresh(status):
    stats = mapping(status.get('print_stats'))
    state = stats.get('state')
    if not mapping(status.get('webhooks')).get('state') or state not in PRINT_STATES:
        return False
    if state in ('printing', 'paused') and stats.get('filename', '') is None:
        return False
    if state == 'paused':
        mmu = mapping(status.get('mmu'))
        return (stats.get('message', '') is not None and mmu.get('reason_for_pause', '') is not None
                and mmu.get('action', '') is not None)
    return True


def file_record(value):
    value = mapping(value)
    name = path(value.get('path'))
    if name is None:
        return None
    return {'path': name, 'modified': bounded(value.get('modified'), 0, 253402300799) or 0,
            'size': int(bounded(value.get('size'), 0, 2**53 - 1) or 0)}
