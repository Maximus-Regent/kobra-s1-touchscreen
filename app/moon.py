"""Moonraker client for the Kobra S1 screen.

Network requests, disk scans and extraction run on background threads. The UI reads
published state, queues work and checks whether cached thumbnail paths still exist.
Nothing here touches LVGL.
"""
import hashlib
from http.client import HTTPException
import json
import logging
import math
import os
import queue
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from material_names import _GRADES
import moon_payload as payload
from thumbs import PLATE_PREVIEW_STAGING, PlatePreviewDeferred, extract_plate_preview
from moonwire import PING, PONG, TEXT, WebSocket
from print_tune import PRESET_FACTORS
from ui_priority import CORE_HEATERS, heaters

BASE = os.environ.get('KOBRA_MOONRAKER', 'http://127.0.0.1:7125')
GCODES = '/userdata/app/gk/printer_data/gcodes'
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache')
# The old extraction cache could contain a PNG checked only by its header.
PLATE_PREVIEW_SUFFIX = '_thumb_plate_v2.png'
PLATE_MEMORY_RETRY_S = 120

# Print/firmware transitions can preempt any screen. Subscribe to progress and
# duration while active even when browsing, so Done can report the final job.
# Keep the loaded filament colour current for the retained Home hero on any view.
HOME_FILAMENT_FIELDS = ['filament', 'gate', 'gate_status', 'gate_color']
PAUSE_STATS = ['state', 'filename', 'message']
COMMON_FIELDS = {'print_stats': PAUSE_STATS, 'webhooks': ['state', 'state_message'],
                 'mmu': HOME_FILAMENT_FIELDS}
TEMPERATURES = {'extruder': ['temperature'], 'heater_bed': ['temperature']}
SLOTS = HOME_FILAMENT_FIELDS + ['gate_material', 'num_gates']
FILE_SLOTS = SLOTS + ['ttg_map', 'reason_for_pause']
VIEW_FIELDS = {
    # Keep the retained Home spool strip and Files plan populated even while
    # another rail tab is visible. A subscription reply replaces the state
    # before the next view's subscription arrives.
    'home': {'mmu': FILE_SLOTS},
    'files': {'mmu': FILE_SLOTS},
    'start': {'mmu': FILE_SLOTS},
    'filament': {'print_stats': PAUSE_STATS, 'mmu': FILE_SLOTS,
                 'mmu_machine': ['unit_0'], 'extruder': ['temperature', 'target']},
    'settings': {'mmu': FILE_SLOTS},
    'controls': {'mmu': FILE_SLOTS},
    'move': {'mmu': FILE_SLOTS, 'toolhead': ['homed_axes']},
    'print': {'print_stats': ['state', 'filename', 'print_duration', 'info', 'message'],
              'mmu': SLOTS + ['reason_for_pause'], 'gcode_move': ['speed_factor'],
              'fan': ['speed'],
              **{obj: ['temperature', 'target'] for obj in TEMPERATURES}},
    'error': {'print_stats': ['state', 'filename', 'message']},
}
ACTIVE_FIELDS = {'virtual_sdcard': ['progress'], 'display_status': ['progress']}
NET_VIEWS = ('offline', 'settings')
FILE_VIEWS = ('home', 'files', 'start', 'print', 'done')
LOCAL_REFRESH = 30.0
PING_INTERVAL = 3.0
RESPONSE_TIMEOUT = 3.0
RECONNECT_DELAYS = (.15, .5, 1.0, 2.0, 4.0, 8.0)
RECONNECT_STABLE = 3.0
# Also bound feedback while an open socket is waiting for firmware startup.
RETRY_FEEDBACK_SECONDS = 15.0


def _subscription(view, state):
    objects = dict(COMMON_FIELDS)
    if view != 'offline':
        objects.update(TEMPERATURES)
    objects.update(VIEW_FIELDS.get(view, {}))
    # Priority needs activity and targets even while the user is browsing.
    objects['idle_timeout'] = ['state']
    objects['heaters'] = ['available_heaters']
    objects['mmu'] = [*objects.get('mmu', ()), 'action']
    if view == 'filament' and _ace_connected(state):
        # GoKlipper can panic on unknown objects. Rinkhals builds a populated
        # Anycubic MMU only after it has discovered the physical filament hub.
        objects['filament_hub'] = ['filament_hubs']
    for name in heaters(state) or CORE_HEATERS:
        fields = objects.get(name, ())
        if 'target' not in fields:
            objects[name] = [*fields, 'target']
    if view == 'print' or (state.get('print_stats') or {}).get('state') in ('printing', 'paused'):
        objects.update(ACTIVE_FIELDS)
        if view != 'print':
            objects['print_stats'] = [*objects['print_stats'], 'print_duration']
    return objects


def _merge_status(previous, patch, objects):
    """Object fields are replacement values, including array and object fields."""
    state = previous
    for obj, fields in patch.items():
        if obj not in objects:
            continue
        before = state.get(obj, {})
        if not isinstance(fields, dict):
            fields = dict.fromkeys(objects[obj])
        delta = {}
        for field in objects[obj]:
            if field in fields:
                value = payload.status_field(obj, field, fields[field])
                if field not in before or before[field] != value:
                    delta[field] = value
        if delta:
            if state is previous:
                state = dict(previous)
            state[obj] = dict(before, **delta)
    return state


def _live_status_change(previous, state, *, view=None):
    """True for visible telemetry, False for sub-display jitter, None for other changes."""
    if previous.keys() != state.keys():
        return None
    visible = False
    for name, fields in state.items():
        before = previous[name]
        if fields is before:
            continue
        if name in CORE_HEATERS:
            if before.keys() != fields.keys() or fields.get('target') != before.get('target'):
                return None
            current, old = fields.get('temperature'), before.get('temperature')
            if current is None or old is None:
                return None
            target = _num(fields.get('target'))
            current, old = _num(current), _num(old)
            if not all(map(math.isfinite, (current, old, target))):
                return True
            if view == 'done' and name == 'heater_bed' and int(current) != int(old):
                # Done truncates the bed reading. This also covers its 36° cooling threshold.
                visible = True
            # Holding, heating and cooling have their own thresholds within a degree.
            visible |= (round(current) != round(old) or
                        (bool(target) and ((current < target - 3) != (old < target - 3) or
                                     (abs(current - target) < 3) != (abs(old - target) < 3))))
        elif name in ('virtual_sdcard', 'display_status'):
            current, old = _num(fields.get('progress')), _num(before.get('progress'))
            if not math.isfinite(current) or not math.isfinite(old):
                return True
            # Sub-percent bar positions and the rounded text/arc have different boundaries.
            visible |= (bool(current) != bool(old) or int(400 * current) != int(400 * old)
                        or round(100 * current) != round(100 * old))
        elif name == 'print_stats':
            if any(fields.get(k) != before.get(k) for k in PAUSE_STATS):
                return None
            visible |= (fields.get('info') != before.get('info') or
                        _num(fields.get('print_duration')) // 5 != _num(before.get('print_duration')) // 5)
        elif name in ('fan', 'gcode_move'):
            field = 'speed' if name == 'fan' else 'speed_factor'
            if (fields.get(field) is None) != (before.get(field) is None):
                return True
            current, old = _num(fields.get(field)), _num(before.get(field))
            if not math.isfinite(current) or not math.isfinite(old):
                return True
            visible |= round(current * 100) != round(old * 100)
            if name == 'gcode_move' and view == 'print':
                # A rounded caption can stay the same as the Tune outline comes or goes.
                visible |= (current in PRESET_FACTORS) != (old in PRESET_FACTORS)
        elif name == 'mmu_machine':
            current, old = fields.get('unit_0') or {}, before.get('unit_0') or {}
            if not isinstance(current, dict) or not isinstance(old, dict):
                return None
            if current.get('dryer_status') != old.get('dryer_status'):
                return None
            if current.get('dryer_status') not in (None, 'stop', ''):
                left, was_left = _num(current.get('dryer_remaining')), _num(old.get('dryer_remaining'))
                visible |= (left > 0) != (was_left > 0) or left // 1 != was_left // 1
                target = 'dryer_target_temp'
                visible |= _num(current.get(target)) // 1 != _num(old.get(target)) // 1
        else:
            return None
    return visible


URGENT = ('pause', 'resume', 'cancel')   # never wait behind a slow start / refresh
LONG = ('filament',)                      # loads/unloads/homing take minutes: own queue
MMU_MOTION = {'Loading', 'Loading Ext', 'Unloading', 'Unloading Ext', 'Forming Tip',
              'Cutting Tip', 'Cutting Filament', 'Heating', 'Checking', 'Homing', 'Selecting', 'Purging'}
PRIORITY_JOBS = {'start', 'filament', 'gcode'}
PRIORITY_STATUS_GRACE = 1.0                # allow the next status publication to pick up the activity
OFFLINE_AFTER = 3                         # consecutive failed attempts before the UI says "offline"
LIGHT_READBACK_GRACE = .35
SLOT_INFO_PATH = '/printer/filament_hub/set_filament_info'
SLOT_INFO_FIELDS = {'print_stats': ['state'], 'idle_timeout': ['state'], 'webhooks': ['state'],
                    'mmu': ['action', 'gate_status', 'gate_color', 'gate_material'],
                    'mmu_machine': ['unit_0'], 'filament_hub': ['filament_hubs']}
SLOT_INFO_READ_FIELDS = {'mmu': ['gate_color', 'gate_material'], 'filament_hub': ['filament_hubs']}
SLOT_INFO_READBACK = 6.0
SLOT_INFO_INTERVAL = .5

log = logging.getLogger('moon')


def _lower_worker_priority():
    try:
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 19)
    except (AttributeError, OSError):
        log.warning('could not lower Moonraker worker priority', exc_info=True)


class MoonError(Exception):
    pass


class MoonReplyError(OSError):
    """The request was sent, but there is no usable acknowledgement."""


class Command:
    """A queued or running user action, and its result when the worker finishes."""

    error = None

    def __init__(self, started, value=None):
        self.started = started
        self.value = value
        self.finished = False
        self.failed = False


class LightCommand(Command):
    # The lamp state after this request. None means its effect is unknown.
    result = None


def paused_runout(status, *, slot_hint=None):
    stats, mmu = status.get('print_stats') or {}, status.get('mmu') or {}
    if stats.get('state') != 'paused':
        return False, None
    reason = (mmu.get('reason_for_pause') or '').strip() or (stats.get('message') or '').strip()
    if not re.search(r'\b(?:run[ -]?out|ran out|out of filament|filament depleted)\b', reason, re.I):
        return False, None
    named = re.search(r'\bslot\s+(\d+)\b', reason, re.I)
    if named:
        slot = int(named[1]) - 1 if len(named[1]) <= 4 else None
    else:
        slot = slot_hint if slot_hint is not None else mmu.get('gate')
    return True, payload.integer(slot, 0, 3)


def gate_has_spool(mmu, gate):
    slots = payload.array(mmu.get('gate_status'))
    return (type(gate) is int and 0 <= gate < len(slots)
            and payload.integer(slots[gate], 1, 2) is not None)


def loaded_gate(mmu):
    gate = mmu.get('gate')
    if str(mmu.get('filament', '')).casefold() == 'loaded' and gate_has_spool(mmu, gate):
        return gate
    return None


def filament_allowed(status, gate, *, slot_hint=None):
    state = (status.get('print_stats') or {}).get('state')
    if state != 'paused':
        return state in ('standby', 'complete', 'cancelled', 'error')
    _, slot = paused_runout(status, slot_hint=slot_hint)
    if slot is None:
        return False
    mmu = status.get('mmu') or {}
    if gate is None:
        return mmu.get('gate') == slot
    return gate == slot and gate_has_spool(mmu, gate)


def _ace_connected(state):
    unit = (state.get('mmu_machine') or {}).get('unit_0') or {}
    return unit.get('vendor') == 'Anycubic' and bool((state.get('mmu') or {}).get('gate_status'))


def _slot_info_block(state, slot):
    if payload.integer(slot, 0, 3) is None:
        return 'Choose a slot from 1 to 4'
    job = (state.get('print_stats') or {}).get('state')
    idle = (state.get('idle_timeout') or {}).get('state')
    if job in ('printing', 'paused') or idle == 'Printing':
        return 'Finish the print before editing filament'
    if (job not in ('standby', 'complete', 'cancelled', 'error') or idle not in ('Ready', 'Idle') or
            (state.get('webhooks') or {}).get('state') != 'ready' or not _ace_connected(state)):
        return 'Wait for the printer and ACE to be ready'
    mmu = state.get('mmu') or {}
    unit = (state.get('mmu_machine') or {}).get('unit_0') or {}
    hub = (state.get('filament_hub') or {}).get('filament_hubs') or {}
    info = hub.get('slots', {}).get(slot, {})
    if mmu.get('action') != 'Idle' or hub.get('status') not in ('ready', None):
        return 'Wait for the ACE to finish moving'
    if hub.get('dryer') not in ('stop', None) or unit.get('dryer_status') not in ('stop', '', None):
        return 'Stop the dryer before editing filament'
    if info.get('status') in ('empty', 'runout') or not gate_has_spool(mmu, slot):
        return 'Load a spool into this slot first'
    if info.get('rfid') == 3:
        return 'Wait for the ACE to read this spool’s RFID tag'
    if info.get('rfid') == 2 or info.get('source') == 1:
        return 'This spool’s RFID tag controls its colour and material'
    if (hub.get('status') != 'ready' or hub.get('dryer') != 'stop' or info.get('status') != 'ready'
            or info.get('rfid') not in (0, 1) or info.get('source') is None):
        return 'Wait for the ACE to report this spool'
    return ''


def _slot_info_matches(state, slot, rgb, material):
    info = ((state.get('filament_hub') or {}).get('filament_hubs') or {}).get('slots', {}).get(slot, {})
    mmu = state.get('mmu') or {}
    colors = mmu.get('gate_color') or []
    materials = mmu.get('gate_material') or []
    expected = int.from_bytes(bytes(rgb), 'big')
    return (info.get('status') == 'ready' and info.get('rgb') == rgb and info.get('material') == material
            and slot < len(colors) and parse_hex(colors[slot]) == expected
            and slot < len(materials) and materials[slot] == material)


def _error_message(body):
    message = payload.mapping(payload.mapping(body).get('error')).get('message')
    return payload.text(message, 300)


def _command_reply(path, method, body):
    if isinstance(body, dict):
        if body.get('error') is not None:
            raise MoonError(_error_message(body) or 'The printer rejected the request')
        result = body.get('result')
        if result == 'ok':
            return
        if isinstance(result, dict):
            if path == '/machine/device_power/device' and result.get('chamber_light') in ('on', 'off'):
                return
            if method == 'DELETE' and payload.path(payload.mapping(result.get('item')).get('path')):
                return
    raise MoonReplyError('Invalid printer acknowledgement')


def _req(path, method='GET', params=None, timeout=6, *, json_body=None):
    url = BASE + path
    if params:
        url += '?' + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    data = b'' if method == 'POST' else None
    headers = {}
    if json_body is not None:
        data = json.dumps(json_body, separators=(',', ':')).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    r = urllib.request.Request(url, method=method, data=data, headers=headers)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            limit = 2 * 1024 * 1024 if path == '/server/files/metadata' else 64 * 1024 if method != 'GET' else None
            raw = resp.read(limit + 1) if limit else resp.read()
            try:
                if limit and len(raw) > limit:
                    raise ValueError('Moonraker response exceeds size limit')
                body = json.loads(raw)
            except (ValueError, RecursionError) as error:
                if method != 'GET':
                    raise MoonReplyError('Invalid printer acknowledgement') from error
                raise
            if method != 'GET':
                _command_reply(path, method, body)
            return body
    except urllib.error.HTTPError as e:
        try:
            msg = _error_message(json.loads(e.read(65536)))
        except (ValueError, RecursionError, OSError, HTTPException):
            msg = None
        raise MoonError(msg or 'HTTP %d' % e.code) from e
    except HTTPException as error:
        raise MoonReplyError('Incomplete printer response') from error


def parse_hex(s):
    value = s.removeprefix('#')[:6] if isinstance(s, str) else ''
    return int(value, 16) if re.fullmatch(r'[0-9a-fA-F]{6}', value) else None


def _num(x, d=0):
    value = payload.number(x)
    return d if value is None else value


# ---------------------------------------------------------------- metadata (normalized)
# {'time': s|None, 'weight': g|None, 'layers': n|None, 'swaps': n|None,
#  'tools': [{'t': tool index, 'type': 'PLA', 'color': 0xRRGGBB|None}],
#  'thumb': path|None, 'thumb_w': px, 'thumb_h': px, 'thumb_small': path|None, 'thumb_small_w': px}

def _meta_moonraker(path, wait):
    m = _req('/server/files/metadata', params={'filename': path}, timeout=8)['result']
    wait()
    if not isinstance(m, dict):
        raise MoonError('Invalid file metadata')
    names = (payload.text(m.get('filament_type')) or '').split(';', payload.MAX_TOOLS)
    types = [name.strip()[:32] for name in names[:payload.MAX_TOOLS]]
    cols = payload.array(m.get('filament_colors'))
    tools = dict.fromkeys(t for t in payload.array(m.get('referenced_tools'))[:payload.MAX_TOOLS]
                          if payload.integer(t, 0, payload.MAX_TOOLS - 1) is not None)
    swaps = payload.integer(m.get('filament_change_count'), 0, 1_000_000)
    if not tools:
        # No trailer: a multi-colour file that swaps uses every named filament; otherwise T0 only.
        named = [i for i, t in enumerate(types) if t]
        tools = named if swaps and len(named) > 1 else [0]
    out = {'time': payload.bounded(m.get('estimated_time'), 0, payload.MAX_DURATION),
           'weight': payload.bounded(m.get('filament_weight_total'), 0, 100_000),
           'layers': payload.integer(m.get('layer_count'), 0, 1_000_000), 'swaps': swaps,
           'tools': [{'t': t, 'type': types[t] if t < len(types) else types[0],
                      'color': parse_hex(payload.text(cols[t], 16)) if t < len(cols) else None} for t in tools]}
    base = os.path.join(GCODES, os.path.dirname(path))
    big = small = None
    variants = []
    for raw in payload.array(m.get('thumbnails'))[:32]:
        th = payload.mapping(raw)
        w = payload.integer(th.get('width'), 1, 8192)
        h = payload.integer(th.get('height'), 1, 8192)
        relative_path = payload.path(th.get('relative_path'))
        if not relative_path or w is None or h is None:
            continue
        variant = os.path.join(base, relative_path), w, h
        variants.append(variant)
        if big is None or w * h > big[1] * big[2]:
            big = variant
        if 60 <= w <= 160 and (small is None or w > small[1]):
            small = variant
    if big:
        out['thumbnail_variants'] = variants
        out['thumb'], out['thumb_w'], out['thumb_h'] = big
        out['thumb_small'], out['thumb_small_w'], out['thumb_small_h'] = small or big
    return out


def _meta_3mf(path, wait, validate_plate=None):
    """Anycubic Slicer Next / Orca '.gcode.3mf' (a zip). Moonraker doesn't index these."""
    import zipfile

    full = os.path.join(GCODES, path)
    with zipfile.ZipFile(full) as archive:
        stat = os.fstat(archive.fp.fileno())
        return _read_3mf(path, archive, stat, wait, validate_plate)


def _read_3mf(path, z, stat, wait, validate_plate=None):
    names = set(z.namelist())
    wait()
    with z.open('Metadata/slice_info.config') as stream:
        si = stream.read(65537)
    if len(si) > 65536:
        raise MoonError('Slice metadata exceeds size limit')
    si = si.decode('utf-8', 'replace')

    def key(k):
        mm = re.search(r'key="%s" value="([^"]*)"' % k, si)
        return mm.group(1) if mm else None
    tools = []
    for attrs in re.findall(r'<filament ([^>]*?)/?>', si):
        a = dict(re.findall(r'(\w+)="([^"]*)"', attrs))
        try:
            tool = int(a.get('id', '1')) - 1
            if 0 <= tool < payload.MAX_TOOLS and len(tools) < payload.MAX_TOOLS:
                tools.append({'t': tool, 'type': payload.text(a.get('type', ''), 32), 'color': parse_hex(a.get('color'))})
        except ValueError:
            pass
    out = {'_revision': (path, stat.st_mtime_ns, stat.st_size),
           'time': payload.bounded(key('prediction'), 0, payload.MAX_DURATION),
           'weight': payload.bounded(key('weight'), 0, 100_000), 'layers': None, 'swaps': None,
           'tools': tools or [{'t': 0, 'type': '', 'color': None}]}
    plates = sorted(n for n in names if re.match(r'Metadata/plate_\d+\.gcode$', n))
    gname = plates[0] if plates else None
    plate = gname[len('Metadata/'):-len('.gcode')] if gname else 'plate_1'
    if gname:   # layer count + swap count from the G-code header (first 64 kB, streamed)
        wait()
        with z.open(gname) as f:
            head = f.read(65536).decode('utf-8', 'replace')
        mm = re.search(r'total layer number:\s*(\d+)', head)
        if mm:
            out['layers'] = int(mm.group(1))
        mm = re.search(r'filament change(?:s| times)?:\s*(\d+)', head, re.I)
        if mm:
            out['swaps'] = int(mm.group(1))
    tag = _tag(path, stat.st_mtime_ns, stat.st_size)
    dst = os.path.join(CACHE, tag + PLATE_PREVIEW_SUFFIX)
    try:
        preview = extract_plate_preview(z, plate, dst, wait, validate_plate)
    except PlatePreviewDeferred:
        # Keep the print plan available while the preview waits for memory.
        out['_preview_retry_at'] = time.monotonic() + PLATE_MEMORY_RETRY_S
        return out
    if preview is not None:
        w, h = preview
        out.update(thumb=dst, thumb_w=w, thumb_h=h, thumbnail_variants=[(dst, w, h)])
    return out


def _when(path, mtime):
    """Sort time. Files that arrived while the clock still said 1970 have useless mtimes, but
    Anycubic Slicer Next names start with the slice time (MMDD-HHMM-...)."""
    mm = re.match(r'(\d{2})(\d{2})-(\d{2})(\d{2})-', os.path.basename(path))
    if mm:
        mo, d, h, mi = map(int, mm.groups())
        if 1 <= mo <= 12 and 1 <= d <= 31 and h < 24 and mi < 60:
            now = time.localtime()
            for y in (now.tm_year, now.tm_year - 1):
                try:
                    t = time.mktime((y, mo, d, h, mi, 0, 0, 0, -1))
                except Exception:
                    break
                if t <= time.time() + 86400:
                    return t
    return mtime if mtime > 946684800 else 0


def file_revision(record):
    return record['path'], record.get('modified_ns', record.get('modified', 0)), record.get('size', 0)


def _tag(path, mtime, size):
    return hashlib.blake2s(repr((path, mtime, size)).encode('utf-8', 'surrogatepass'), digest_size=20).hexdigest()


def _prune_cache(keep):
    try:
        for n in os.listdir(CACHE):
            if n.endswith('_thumb_plate.png') or (
                    n.endswith(('_thumb.png', '_thumb_small.png', PLATE_PREVIEW_SUFFIX))
                    and n.rsplit('_thumb', 1)[0] not in keep):
                os.remove(os.path.join(CACHE, n))
    except Exception:
        pass


META_CACHE_LIMIT = 128


def remember_metadata(cache, path, value):
    # Only the metadata worker writes. Refresh the insertion order when a
    # file is reread, then release the oldest completed entry at the cap.
    cache.pop(path, None)
    cache[path] = value
    if len(cache) > META_CACHE_LIMIT:
        del cache[next(iter(cache))]


def _unavailable_metadata():
    return {'failed': True, 'time': None, 'weight': None, 'layers': None, 'swaps': None,
            'tools': [{'t': 0, 'type': '', 'color': None}]}


class Moon:
    def __init__(self, notify=lambda: None, defer_background=False):
        self.notify = notify
        self.live_notify = None
        self.prefetch_notify = None
        self.prefetch_idle = None
        self.prefetch_visible = None
        self._background = threading.Event()
        self._initial_status_done = threading.Event()
        self._retry_subscription = threading.Event()
        self._retry_lock = threading.Lock()
        self._connection_retry = None, None  # (phase, UI deadline)
        self.state = {'online': False, 'booting': True}
        self.light = None
        self._light_revision = 0
        self._light_ack = None
        self.files = []            # [{'path','modified','size'}], newest first
        self.files_ready = False
        self.files_loaded = False  # At least one successful Moonraker file-list read.
        self.files_failed = False
        self.files_retrying = False
        self.files_subscription = None  # Subscription whose file-list attempt finished.
        self._files_listing = False
        self.cache_dir = CACHE
        self._by_path = {}
        self._files_lock = threading.Lock()
        self.history = []          # newest first
        self.net = {}              # {'ip','ssid','signal'}
        self.versions = '', ''
        self.versions_checked = False
        self._next_version_query = 0.0
        self.meta_ver = 0          # bumps whenever a metadata fetch finishes
        self.files_ver = 0
        self.notice = None         # (text, is_error, monotonic time) - shown as a toast
        self.offline_since = None  # monotonic time the connection first failed (None = online)
        self.memory_event_at = 0.0  # Written by the status subscription thread.
        self.last_online = {}      # last good status, for the offline screen
        self._fails = 0
        self._view = 'home'
        self._wake, self._signal = socket.socketpair()
        self._signal.setblocking(False)
        self._refresh = threading.Condition()
        self._refresh_work = set()
        self._light_check = None
        self._light_preview = None
        self._light_followup = None
        self._file_events = []
        self._last_local = float('-inf')
        self._meta = {}
        self._meta_fail = {}
        self._queued = set()
        self._want = queue.Queue()
        self._files_meta_wanted = ()
        self._meta_ready = threading.Event()
        self._meta_ready.set()
        self.validate_plate = None
        self._jobs = queue.Queue()
        self._urgent = queue.Queue()
        self._long = queue.Queue()
        self.busy = {}             # tag -> what, for queued/running commands the UI shows as busy
        self.command_version = 0
        self._commands = {}
        self._command_lock = threading.Lock()
        self._ace_motion_lock = threading.Lock()
        self._runout = None        # (slot, spool present, observed unloaded, recovery token)
        self._fed_runout = None    # token from a verified Load command
        self._unfed_runout = None  # verified Unload waiting for subscription telemetry
        self._priority_jobs = set()
        self._priority_lock = threading.Lock()
        self.priority_until = 0.0
        self._last_files = self._last_files_request = float('-inf')
        if not defer_background:
            self.start_background()
        threading.Thread(target=self._subscribe, daemon=True).start()

    def wait_initial_status(self, timeout):
        self._initial_status_done.wait(timeout)

    # ---------- subscription ----------
    def start_background(self):
        if self._background.is_set():
            return
        self._background.set()
        threading.Thread(target=self._start_workers, name='moon-refresh', daemon=True).start()

    def _start_workers(self):
        # Thread.start waits for each worker to enter Python. Keep the fan-out
        # off the UI thread so the first scanout can go straight into dispatch.
        workers = ((self._meta_loop, ()), *((self._job_loop, (jobs,))
                                            for jobs in (self._jobs, self._urgent, self._long)))
        for target, args in workers:
            try:
                threading.Thread(target=target, args=args, daemon=True).start()
            except RuntimeError:
                log.exception('Could not start Moonraker worker %s', target.__name__)
        self._refresh_loop()

    @property
    def retry_status(self):
        phase, deadline = self._connection_retry
        if deadline is not None:
            return 'pending' if time.monotonic() < deadline else 'failed'
        return phase

    def retry_deadline(self):
        return self._connection_retry[1]

    def retry_connection(self):
        with self._retry_lock:
            if self.retry_status == 'pending':
                return
            self._connection_retry = 'queued', time.monotonic() + RETRY_FEEDBACK_SECONDS
            self._retry_subscription.set()
        self.notify()

    def _set_light(self, on, *, revision=None):
        with self._command_lock:
            if revision is not None and self._light_revision != revision:
                return self.light
            self._light_revision += 1
            changed = self.light != on
            self.light = on
            self._light_ack = None
        if changed:
            self.notify()
        return on

    @property
    def light_deadline(self):
        preview = self._light_preview
        return preview[1] if preview is not None else 0.0

    def light_status(self, now):
        command = self.command('light')
        if command is not None:
            return command.value, True
        preview = self._light_preview
        if preview is not None:
            command, deadline = preview
            return command.value, command.result is None or now < deadline
        return self.light, False

    def set_view(self, view):
        if self._view != view:
            previous = self._view
            self._view = view
            # Browse rail views with the same fields already share a subscription.
            # Controls gets both core heater targets through _subscription().
            if ((previous == 'offline') != (view == 'offline')
                    or VIEW_FIELDS.get(previous) != VIEW_FIELDS.get(view)):
                try:
                    self._signal.send(b'v')
                except BlockingIOError:
                    pass  # A queued byte already wakes the worker.
            if view in NET_VIEWS:
                self._schedule_refresh('net')
            elif view in FILE_VIEWS:
                self._schedule_refresh()

    def _schedule_refresh(self, *items):
        with self._refresh:
            self._refresh_work.update(items)
            self._refresh.notify()

    def _schedule_file_change(self, notice):
        with self._refresh:
            if len(self._file_events) >= 128:
                self._file_events.clear()
                self._refresh_work.add('files')
            elif 'files' not in self._refresh_work:
                self._file_events.append(notice)
            self._refresh.notify()

    def _refresh_loop(self):
        _lower_worker_priority()
        self._background.wait()
        self._read_net()
        next_net = time.monotonic() + LOCAL_REFRESH
        while True:
            with self._refresh:
                if not self._refresh_work and not self._file_events:
                    net = next_net if self._view in NET_VIEWS else float('inf')
                    catalog = self._last_local + LOCAL_REFRESH if self._view in FILE_VIEWS else float('inf')
                    due = min(net, catalog)
                    self._refresh.wait(None if due == float('inf') else max(0, due - time.monotonic()))
                work, self._refresh_work = self._refresh_work, set()
                events, self._file_events = self._file_events, []
                light_check, self._light_check = self._light_check, None
            if 'light' in work:
                self._read_light(light_check)
            if 'files' in work or any(not self.apply_file_change(notice) for notice in events):
                self.refresh_files()
                self._last_local = time.monotonic()
            else:
                if 'files_retry' in work:
                    self.refresh_files(include_history=False)
                    self._last_local = time.monotonic()
                if 'history' in work:
                    self.refresh_history()
                if self._view in FILE_VIEWS and time.monotonic() - self._last_local >= LOCAL_REFRESH:
                    self.refresh_local_files()
                    self._last_local = time.monotonic()
            if 'net' in work or (self._view in NET_VIEWS and time.monotonic() >= next_net):
                self._read_net()
                next_net = time.monotonic() + LOCAL_REFRESH

    def _failed_subscription(self, error):
        self._fails += 1
        if self._fails in (1, OFFLINE_AFTER):
            log.warning('Moonraker subscription failed: %s', error)
        if self.offline_since is None:
            self.offline_since = time.monotonic()
        state = self.state
        if self._fails >= OFFLINE_AFTER or not state.get('online'):
            state = {'online': False, 'error': str(error)[:160]}
        elif not state.get('stale'):
            state = dict(state, stale=True)
        with self._retry_lock:
            retry_failed = self._connection_retry[0] == 'connecting'
            if retry_failed:
                self._connection_retry = 'failed', None
        self._publish_state(state)
        if retry_failed:
            self.notify()

    def _subscribe(self):
        _lower_worker_priority()
        if not self._background.is_set():
            try:
                self._initial_status()
            finally:
                self._initial_status_done.set()
            self._background.wait()
        retry = 0
        while True:
            ws = None
            self._subscription_ready_at = None
            try:
                ws = WebSocket.connect(BASE)
                self._subscription_session(ws)
            except (OSError, ValueError, RecursionError, MoonError) as error:
                if self._subscription_ready_at is not None:
                    age = time.monotonic() - self._subscription_ready_at
                    retry = 0 if age >= RECONNECT_STABLE else 1
                self._failed_subscription(error)
            finally:
                if ws is not None:
                    ws.close()
            self._retry_subscription.wait(RECONNECT_DELAYS[retry])
            with self._retry_lock:
                self._retry_subscription.clear()
                phase, deadline = self._connection_retry
                if phase == 'queued':
                    # A tap during a failed automatic attempt wakes the next attempt.
                    self._connection_retry = 'connecting', deadline
            retry = min(retry + 1, len(RECONNECT_DELAYS) - 1)

    def _initial_status(self):
        """Fetch only the first view's printer status, before websocket startup."""
        objects = _subscription('home', self.state)
        query = '&'.join(urllib.parse.quote(obj) + '=' + ','.join(fields)
                         for obj, fields in objects.items())
        try:
            status = _req('/printer/objects/query?' + query, timeout=.65)['result']['status']
            state = _merge_status({'online': True}, status, objects)
        except (AttributeError, KeyError, MoonError, OSError, TypeError, ValueError, RecursionError):
            return  # The websocket worker owns failure and retry state after first paint.
        if payload.status_is_fresh(state):
            self.last_online = state
            self._publish_state(state)

    def _subscription_session(self, ws):
        state = {}
        objects = None
        pending = None
        buffered = []
        request_id = 0
        eventtime = float('-inf')
        last_raw = None
        next_ping = time.monotonic() + PING_INTERVAL
        pong_deadline = float('inf')
        ping = None
        refresh = True
        while True:
            now = time.monotonic()
            wanted = _subscription(self._view, state)
            if pending is None and wanted != objects:
                request_id += 1
                ws.send_json({'jsonrpc': '2.0', 'method': 'printer.objects.subscribe',
                              'params': {'objects': wanted}, 'id': request_id})
                pending = wanted, now + RESPONSE_TIMEOUT, eventtime
                buffered.clear()
            subscribe_deadline = pending[1] if pending else float('inf')
            if now >= subscribe_deadline:
                raise MoonError('Printer subscription timed out')
            if now >= pong_deadline:
                raise MoonError('Moonraker did not answer its keep-alive')
            if now >= next_ping:
                ping = os.urandom(4)
                ws.send(PING, ping)
                pong_deadline = now + RESPONSE_TIMEOUT
                next_ping = now + PING_INTERVAL
            frame = ws.receive(max(0, min(next_ping, pong_deadline, subscribe_deadline) - now), self._wake)
            if frame is None:
                continue
            opcode, data = frame
            if opcode == PONG and data == ping:
                pong_deadline = float('inf')
            if opcode != TEXT:
                continue
            message = json.loads(data)
            if not isinstance(message, dict):
                continue
            method = message.get('method')
            params = message.get('params', ())
            if not isinstance(params, (list, tuple)):
                params = ()
            if pending is not None and type(message.get('id')) is int and message['id'] == request_id:
                result = message.get('result')
                if not isinstance(result, dict) or not isinstance(result.get('status'), dict):
                    raise MoonError(_error_message(message) or 'Invalid subscription response')
                when = payload.number(result.get('eventtime'))
                if when is None or when < pending[2]:
                    raise MoonError('Invalid or outdated subscription timestamp')
                objects, pending = pending[0], None
                eventtime = when
                state = _merge_status({'online': True}, result['status'], objects)
                if not state.get('webhooks') or not state.get('print_stats'):
                    raise MoonError('Printer status unavailable')
                for when, delta in sorted(buffered, key=lambda update: update[0]):
                    if when >= eventtime:
                        state = _merge_status(state, delta, objects)
                        eventtime = when
                buffered.clear()
                if refresh:
                    self._subscription_ready_at = time.monotonic()
                    if self._fails:
                        self._request_memory_shed()
                    self._fails = 0
                    self.offline_since = None
                    self._schedule_refresh('light', 'files')
                    refresh = False
            elif method == 'notify_status_update' and len(params) >= 2 and isinstance(params[0], dict):
                delta, when = params[0], payload.number(params[1])
                if when is None:
                    continue
                if pending is not None and when >= pending[2] and len(buffered) < 128:
                    buffered.append((when, delta))
                if objects is not None and when >= eventtime:
                    state = _merge_status(state, delta, objects)
                    eventtime = when
            elif method == 'notify_klippy_disconnected':
                self._request_memory_shed()
                raise MoonError('Printer firmware disconnected')
            elif method == 'notify_klippy_ready':
                self._request_memory_shed()
                objects, pending = None, None  # Klippy discarded the old subscription.
                eventtime = float('-inf')  # and its clock: the new session's snapshot may be older.
            elif method == 'notify_klippy_shutdown' and state.get('online'):
                state = dict(state, webhooks=dict(state.get('webhooks', {}), state='shutdown'))
            elif method == 'notify_filelist_changed':
                self._request_memory_shed()
                if params and isinstance(params[0], dict) and any(
                        payload.mapping(params[0].get(key)).get('root') == 'gcodes' for key in ('item', 'source_item')):
                    self._schedule_file_change(params[0])
            elif params and isinstance(params[0], dict):
                notice = params[0]
                if method == 'notify_power_changed' and notice.get('device') == 'chamber_light':
                    light = notice.get('status')
                    if light in ('on', 'off'):
                        self._set_light(light == 'on')
                elif method == 'notify_history_changed':
                    self._schedule_refresh('history')
            if state.get('online') and state is not last_raw:
                if payload.status_is_fresh(state):
                    if (self._connection_retry[0] is not None
                            and state['webhooks'].get('state') != 'startup'):
                        with self._retry_lock:
                            self._connection_retry = None, None
                    self.last_online = state
                    self._publish_state(state)
                    state = self.state
                else:
                    self._publish_state(dict(self.last_online or state, stale=True))
                last_raw = state


    def _request_memory_shed(self):
        self.memory_event_at = time.monotonic()
        self.notify()

    def _publish_state(self, state):
        # The watchdog's slow update can still revisit metadata and cache freshness.
        if self.state != state:
            live = self.live_notify
            change = _live_status_change(self.state, state, view=self._view) if live is not None else None
            self._observe_runout(state)
            self.state = state
            if state.get('online'):
                self._initial_status_done.set()
            if change is None:
                self.notify()
            elif change:
                live()

    def _observe_runout(self, state):
        if not state.get('online') or state.get('stale'):
            return
        previous = self._runout
        runout, slot = paused_runout(state, slot_hint=self.runout_slot)
        if not runout:
            self._runout = None
            return
        mmu = state.get('mmu') or {}
        present = gate_has_spool(mmu, slot)
        filament = str(mmu.get('filament', '')).casefold()
        unloaded = filament == 'unloaded' or (filament == 'loaded' and mmu.get('gate') != slot)
        if unloaded:
            self._unfed_runout = None
        if previous and previous[0] == slot and (present or not previous[1]):
            self._runout = slot, present, unloaded or previous[2], previous[3]
        else:
            self._runout = slot, present, unloaded, object()

    @property
    def runout_slot(self):
        recovery = self._runout
        return recovery[0] if recovery else None

    def runout_status(self, state):
        recovery = self._runout
        runout, slot = paused_runout(state, slot_hint=recovery[0] if recovery else None)
        if not runout or recovery is None:
            return runout, slot, False
        # A replacement in the bay can arrive while the toolhead reading still
        # says Loaded from before the runout. Require a confirmed feed.
        loaded = (slot is not None and slot == recovery[0] and
                  loaded_gate(state.get('mmu') or {}) == slot and
                  recovery[3] is not self._unfed_runout and
                  (recovery[2] or recovery[3] is self._fed_runout) and
                  not self.busy.get('filament'))
        return True, slot, loaded

    @property
    def runout_token(self):
        recovery = self._runout
        return recovery[3] if recovery else None

    def filament_moving(self, state):
        action = (state.get('mmu') or {}).get('action')
        return bool(self.busy.get('filament') or (isinstance(action, str) and action in MMU_MOTION))

    def resume_allowed(self, state, *, runout_hold=None):
        if (not state.get('online') or state.get('stale') or
                (state.get('print_stats') or {}).get('state') != 'paused' or self.filament_moving(state)):
            return False
        runout, _, loaded = self.runout_status(state)
        if runout_hold is not None:
            # Confirmation belongs to the runout shown when the hold began.
            return runout and runout_hold is self.runout_token
        return not runout or loaded

    def _read_light(self, command=None):
        with self._command_lock:
            preview = self._light_preview
            if command is not None:
                if preview is None or preview[0] is not command:
                    return
            elif preview is not None or self.command('light') is not None:
                return  # The latest command owns the next readback.
            revision = self._light_revision
        confirmed = None
        try:
            for dev in _req('/machine/device_power/devices')['result']['devices']:
                if dev['device'] == 'chamber_light' and dev['status'] in ('on', 'off'):
                    confirmed = dev['status'] == 'on'
                    break
        except Exception:
            pass
        if command is not None:
            self._finish_light_check(command, confirmed, revision)
        elif confirmed is not None:
            self._set_light(confirmed, revision=revision)

    def _read_net(self):
        import subprocess

        net = {}
        try:
            out = subprocess.run(['ifconfig', 'wlan0'], capture_output=True, text=True, timeout=3).stdout
            mm = re.search(r'inet addr:([0-9.]+)', out)
            net['ip'] = mm.group(1) if mm else None
            out = subprocess.run(['iw', 'dev', 'wlan0', 'link'], capture_output=True, text=True, timeout=3).stdout
            mm = re.search(r'SSID: (.*)', out)
            net['ssid'] = mm.group(1).strip() if mm else None
            mm = re.search(r'signal: (-?\d+)', out)
            net['signal'] = int(mm.group(1)) if mm else None
        except Exception as e:
            log.warning('net: %s', e)
        if self.net != net:
            self.net = net
            self.notify()

    def request_versions(self):
        now = time.monotonic()
        if now >= self._next_version_query and not all(self.versions):
            self._next_version_query = now + 60
            self.send('versions', long=True)

    def _read_versions(self):
        firmware, rinkhals = self.versions

        def version(value):
            value = ' '.join(value.split()) if isinstance(value, str) else ''
            return '' if value.lower() in ('?', 'unknown', 'n/a') else value

        if not firmware:
            try:
                info = _req('/printer/info', timeout=2)['result']
                firmware = version(info.get('firmware_version')) or version(info.get('software_version'))
                rinkhals = rinkhals or version(info.get('rinkhals_version'))
            except (OSError, ValueError, RecursionError, KeyError, TypeError, AttributeError, MoonError):
                pass
        if not rinkhals:
            try:
                versions = _req('/machine/update/status', timeout=2)['result']['version_info']
                for name, entry in versions.items():
                    if name.lower() == 'rinkhals':
                        rinkhals = version(entry.get('version'))
                        break
            except (OSError, ValueError, RecursionError, KeyError, TypeError, AttributeError, MoonError):
                pass
        if not self.versions_checked or self.versions != (firmware, rinkhals):
            self.versions = firmware, rinkhals
            self.versions_checked = True
            self.notify()

    def refresh_files_on_open(self):
        now = time.monotonic()
        if now - max(self._last_files, self._last_files_request) >= 10:
            self._last_files_request = now
            self._schedule_refresh('files')

    def retry_files(self):
        """Join a scheduled or active file-list read, or queue one on the refresh worker."""
        with self._refresh:
            state = self.state
            if (not self.files_failed or self.files_retrying
                    or not state.get('online') or state.get('stale')):
                return
            self.files_retrying = True
            self.files_ver += 1
            if not self._files_listing and 'files' not in self._refresh_work:
                self._refresh_work.add('files_retry')
                self._refresh.notify()
        self.notify()

    def refresh_files(self, *, include_history=True):
        """Blocking - call from a worker thread (or use send('refresh'))."""
        self._last_files = time.monotonic()
        with self._files_lock:
            with self._refresh:
                self._files_listing = True
                self._refresh_work.discard('files_retry')
            # Capture before the request so a reply crossing a reconnect cannot certify the new session.
            subscription = getattr(self, '_subscription_ready_at', None)
            failed = False
            try:
                rows = _req('/server/files/list', params={'root': 'gcodes'})['result']
                if not isinstance(rows, list):
                    raise MoonError('Invalid file list')
                out = {}
                for row in rows:
                    record = payload.file_record(row)
                    if record is not None:
                        name = record['path']
                        existing = out.get(name)
                        if existing is None or existing['modified'] <= record['modified']:
                            out[name] = record
                if rows and not out:
                    raise MoonError('File list contained no valid records')
            except Exception as e:
                failed = True
                log.warning('files: %s', e)
                out = dict(self._by_path)  # Keep the last good catalog on a failed read.
            try:
                self._scan_local_files(out)
                self._publish_files(out)
            finally:
                with self._refresh:
                    changed = (not self.files_ready or failed != self.files_failed or self.files_retrying
                               or subscription != self.files_subscription)
                    self.files_loaded = self.files_loaded or not failed
                    self.files_failed = failed
                    self.files_ready = True
                    self.files_subscription = subscription
                    self.files_retrying = self._files_listing = False
                    if changed:
                        self.files_ver += 1
                if changed:
                    self.notify()
        if include_history:
            self.refresh_history()

    def refresh_local_files(self):
        """Reconcile files the local slicer writes without Moonraker notifications."""
        with self._files_lock:
            out = dict(self._by_path)
            self._scan_local_files(out)
            self._publish_files(out)

    def _scan_local_files(self, out):
        local = {}
        try:   # sliced projects (.gcode.3mf) straight from disk
            for root, dirs, names in os.walk(GCODES):
                dirs[:] = [d for d in dirs if not d.startswith('.')]
                for nm in names:
                    if nm.lower().endswith('.gcode.3mf') and not nm.startswith('.'):
                        p = os.path.join(root, nm)
                        try:
                            st = os.stat(p)
                        except FileNotFoundError:  # upload/deletion raced this enumeration
                            continue
                        rel = os.path.relpath(p, GCODES)
                        if payload.path(rel):
                            local[rel] = {'path': rel, 'modified': st.st_mtime, 'modified_ns': st.st_mtime_ns,
                                          'size': st.st_size}
        except OSError as e:
            log.warning('3mf scan: %s', e)
            return
        for path in list(out):
            if path.lower().endswith('.gcode.3mf'):
                del out[path]
        out.update(local)

    def apply_file_change(self, notice):
        """Apply one Moonraker file event on the catalog worker. False requests reconciliation."""
        notice = payload.mapping(notice)
        action = notice.get('action')
        if action not in ('create_file', 'modify_file', 'delete_file', 'move_file'):
            return False
        item = payload.mapping(notice.get('item'))
        source = payload.mapping(notice.get('source_item'))
        path = payload.path(item.get('path')) if item.get('root') == 'gcodes' else None
        old = payload.path(source.get('path')) if source.get('root') == 'gcodes' else None
        if not path and not old:
            return False
        if (item.get('root') == 'gcodes' and path is None or source.get('root') == 'gcodes' and old is None):
            return False
        if action == 'move_file' and not source:
            return False
        record = None
        if path and action != 'delete_file':
            if any(payload.number(item.get(k)) is None for k in ('modified', 'size')):
                return False
            record = payload.file_record(item)
        with self._files_lock:
            out = dict(self._by_path)
            previous = out.get(path)
            if record and previous and record['modified'] < previous['modified']:
                return False  # A delayed event or a replacement with a preserved mtime. Re-read the catalog.
            if old and action == 'move_file':
                out.pop(old, None)
            if path:
                if action == 'delete_file':
                    out.pop(path, None)
                elif path.lower().endswith('.gcode.3mf'):
                    try:
                        stat = os.stat(os.path.join(GCODES, path))
                    except OSError:
                        return False
                    out[path] = dict(path=path, modified=stat.st_mtime,
                                     modified_ns=stat.st_mtime_ns, size=stat.st_size)
                else:
                    out[path] = record
            self._publish_files(out)
        return True

    def _publish_files(self, out):
        if out == self._by_path:
            return
        files = sorted(out.values(), key=lambda f: (-_when(f['path'], f['modified']), f['path'].lower()))
        self._by_path = out
        self.files = files
        self.files_ver += 1
        self.notify()
        _prune_cache({_tag(*file_revision(f)) for f in files if f['path'].lower().endswith('.gcode.3mf')})

    def refresh_history(self):
        try:
            h = _req('/server/history/list', params={'limit': 5, 'order': 'desc'})['result']['jobs']
            if not isinstance(h, list):
                return
            h = [{'filename': job['filename'], 'exists': job.get('exists') is not False}
                 for job in map(payload.mapping, h[:5]) if payload.path(job.get('filename'))]
            if h != self.history:
                self.history = h
                self.files_ver += 1
                self.notify()
        except Exception:
            pass

    # ---------- metadata ----------
    def set_touching(self, touching):
        if touching and self._meta_ready.is_set():
            self._meta_ready.clear()
        elif not touching and not self._meta_ready.is_set():
            self._meta_ready.set()

    def _meta_retry_due(self, revision):
        path = revision[0]
        meta = self._meta.get(path)
        if meta and (retry_at := meta.get('_preview_retry_at')) is not None:
            return meta.get('_revision') != revision or time.monotonic() >= retry_at
        return time.time() - self._meta_fail.get(path, 0) > 20

    def meta(self, path):
        """Normalized metadata dict, or None while it's still being fetched in the background."""
        if not path:
            return {}
        if not payload.path(path):
            return _unavailable_metadata()
        f = self._by_path.get(path)
        revision = file_revision(f) if f else (path, 0, 0)
        m = self._meta.get(path)
        missing = [k for k in ('thumb', 'thumb_small') if m and m.get(k) and not os.path.isfile(m[k])]
        fresh = m is not None and m.get('_revision') == revision and not missing and '_preview_retry_at' not in m
        if not fresh and path not in self._queued and self._meta_retry_due(revision):
            self._queued.add(path)
            self._want.put(path)
        if m is None and path in self._meta_fail:
            # couldn't read it: still printable, the owner just picks the slot
            return _unavailable_metadata()
        # Keep the plan and text available while the images are recreated. Returning
        # different image sources also invalidates the retained thumbnail regions.
        if missing:
            unavailable = {m[key] for key in missing}
            variants = [item for item in m.get('thumbnail_variants', ()) if item[0] not in unavailable]
            return dict(m, thumbnail_variants=variants, **dict.fromkeys(missing))
        return m

    def prefetch_file_metadata(self, records):
        """The newest Files window supersedes queued read-ahead on a page change."""
        wanted = tuple(map(file_revision, records))
        if self._files_meta_wanted != wanted:
            self._files_meta_wanted = wanted
            self._want.put(None)

    def file_metadata(self, revision):
        """Read an already-published revision without touching the filesystem."""
        metadata = self._meta.get(revision[0])
        return metadata if metadata and metadata.get('_revision') == revision else None

    def prefetch_settled(self, revisions):
        return all(self.file_metadata(revision) is not None or revision[0] in self._meta_fail
                   for revision in revisions)

    def _meta_loop(self):
        _lower_worker_priority()
        # Only this thread queues plate writes, so startup cleanup cannot race a copy.
        try:
            os.unlink(os.path.join(CACHE, PLATE_PREVIEW_STAGING))
        except OSError:
            pass
        wait = self._meta_ready.wait

        def needs_metadata(revision):
            meta = self.file_metadata(revision)
            return meta is None or '_preview_retry_at' in meta

        while True:
            try:
                path = self._want.get_nowait()
            except queue.Empty:
                path = None
            if path is None:
                wanted = self._files_meta_wanted
                if self.prefetch_idle is not None and not self.prefetch_idle():
                    wanted = tuple(entry for entry in wanted if self.prefetch_visible(entry[0]))
                candidate = next((entry for entry in wanted
                                  if needs_metadata(entry) and self._meta_retry_due(entry)), None)
                if candidate is None:
                    outstanding = bool(self._files_meta_wanted)
                    if self.prefetch_idle is not None:
                        outstanding = any(needs_metadata(entry) for entry in self._files_meta_wanted)
                    try:
                        path = self._want.get(timeout=1 if outstanding else None)
                    except queue.Empty:
                        continue
                    if path is None:
                        continue
                else:
                    path = candidate[0]
            wait()
            if (self.prefetch_idle is not None and path not in self._queued and
                    not self.prefetch_idle() and not self.prefetch_visible(path)):
                continue
            published = False
            try:
                f = self._by_path.get(path)
                if path.lower().endswith('.gcode.3mf'):
                    m = _meta_3mf(path, wait, self.validate_plate)
                else:
                    m = _meta_moonraker(path, wait)
                wait()
                revision = file_revision(f) if f else (path, 0, 0)
                if f and m.get('_revision', revision) != revision:
                    remember_metadata(self._meta_fail, path, time.time())
                    continue
                m['_revision'] = revision
                if f != self._by_path.get(path):
                    continue
                remember_metadata(self._meta, path, m)
                published = True
                self._meta_fail.pop(path, None)
            except Exception as e:   # not cached: retried after 20 s (e.g. metadata still being extracted)
                log.warning('meta %s: %s', path, e)
                remember_metadata(self._meta_fail, path, time.time())
            finally:
                explicit = path in self._queued
                self._queued.discard(path)
                if explicit or self.prefetch_notify is None or self.prefetch_visible(path):
                    self.meta_ver += 1
                    self.notify()
                else:
                    self.prefetch_notify(published)

    # ---------- commands (queued, never block the UI) ----------
    @property
    def priority_busy(self):
        with self._priority_lock:
            return bool(self._priority_jobs) or time.monotonic() < self.priority_until

    def command(self, key):
        return self._commands.get(key)

    def slot_info_editable(self, slot: int) -> tuple[bool, str]:
        state = self.state
        if not state.get('online') or state.get('stale'):
            return False, 'Wait for the printer to reconnect'
        if self.busy.get('filament') or self.busy.get('dryer'):
            return False, 'Wait for the ACE to finish its current action'
        reason = _slot_info_block(state, slot)
        return not reason, reason

    def set_slot_info(self, slot: int, rgb: tuple[int, int, int], material: str) -> Command:
        # An invalid index still completes through the command error path.
        slot = payload.integer(slot, 0, 3)
        return self.send('slot_info', key=('slot_info', slot), slot=slot,
                         rgb=payload.rgb_channels(rgb), material=material, what='Saving filament')

    def send(self, kind, *, key=None, intent=None, **kw):
        if kind == 'light':
            return self._queue_light(kw)
        if key is None:
            if kind == 'gcode' and not kw.get('tag'):
                key = kind, kw.get('script'), tuple(kw.get('scripts') or ()), tuple(kw.get('after') or ())
            elif kind == 'delete':
                key = kind, kw['path']
            else:
                key = kw.get('tag') or kind
        now = time.monotonic()
        with self._command_lock:
            if kw.get('tag') == 'jog' and 'jog' in self.busy:
                return None
            previous = self._commands.get(key)
            # For a heater, only the latest queued target can make a tap redundant.
            if previous is not None and (intent is None or intent == previous.value):
                return previous if kind == 'slot_info' else None
            notice = self.notice
            if notice is not None and len(notice) > 6 and notice[6] == key:
                self.notice = None
            command = self._commands[key] = Command(now, kw.get('on') if intent is None else intent)
            self.command_version += 1
            if kw.get('tag'):
                self.busy[kw['tag']] = kw.get('what', kind)
        if kind in PRIORITY_JOBS:
            token = kw['_priority_job'] = object()
            with self._priority_lock:
                self._priority_jobs.add(token)
        jobs = self._urgent if kind in URGENT else self._long if kind in LONG or kw.get('long') else self._jobs
        jobs.put((kind, kw, key, command))
        self.notify()
        return command

    def _queue_light(self, kw):
        now = time.monotonic()
        with self._command_lock:
            previous = self.command('light')
            on = kw.get('on', not self.light_status(now)[0])
            if previous is not None and on == previous.value:
                return None
            self._light_revision += 1
            self._light_preview = None
            notice = self.notice
            if notice is not None and len(notice) > 6 and notice[6] == 'light':
                self.notice = None
            command = self._light_followup
            if command is None:
                command = self._commands['light'] = LightCommand(now, on)
                if previous is not None:
                    self._light_followup = command
                # Reserve the follow-up's place in the FIFO at the first extra tap.
                kw['after_light'] = previous
                self._jobs.put(('light', kw, 'light', command))
            else:
                command.value = on
            self.command_version += 1
        self.notify()
        return command

    def _apply_light(self, command, previous):
        with self._command_lock:
            if self._light_followup is command:
                self._light_followup = None
            on = command.value
        action = 'on' if on else 'off'
        if previous is None or previous.result != on:
            _req('/machine/device_power/device', 'POST', {'device': 'chamber_light', 'action': action})
            with self._command_lock:
                self._light_ack = on
            log.info('sent light %s', action)
        else:
            log.info('skipped light follow-up: already requested %s', action)
        command.result = on

    def _schedule_light_check(self, command):
        with self._command_lock:
            self._light_revision += 1
            if self.command('light') is not command:
                return
            deadline = time.monotonic() + LIGHT_READBACK_GRACE if command.result is not None else 0.0
            self._light_preview = command, deadline
        with self._refresh:
            self._light_check = command
            self._refresh_work.add('light')
            self._refresh.notify()

    def _finish_command(self, key, command, failed, tag=None):
        with self._command_lock:
            command.failed = failed
            if isinstance(key, tuple) and key[:1] == ('speed',):
                command.finished_at = time.monotonic()
            command.finished = True
            if self._commands.get(key) is command:
                self._commands.pop(key)
                if tag:
                    self.busy.pop(tag, None)
            self.command_version += 1
        self.notify()

    def _finish_light_check(self, command, confirmed, revision):
        with self._command_lock:
            preview = self._light_preview
            if preview is None or preview[0] is not command:
                return
            if self._light_revision != revision:
                confirmed = self.light
            else:
                # Acknowledgement survives a rejection but is discarded when a
                # later POST may have changed the lamp without confirming it.
                observed = self._light_ack if confirmed is None else confirmed
                if observed is not None:
                    self.light = observed
                    self._light_ack = None
                    self._light_revision += 1
            notice = self.notice
            light_notice = notice is not None and len(notice) > 6 and notice[6] == 'light'
            if confirmed == command.value:
                if light_notice:
                    self.notice = None
            elif notice is None:
                self.notice = ('Light state unconfirmed', True, time.monotonic(), 'light', None,
                               'Light state unconfirmed', 'light')
            self._light_preview = None
            self.command_version += 1
        self.notify()

    def _command_error(self, key, kind, what, kw, error):
        log.error('command %s failed: %s', kind, error)
        msg = str(error).removeprefix('Error while trying to print: ')
        transport = isinstance(error, OSError)
        if transport:
            short = '%s · no reply' % what
        elif kind == 'resume' and msg.startswith('Wait for filament'):
            short = 'Check filament before resuming'
        else:
            short = '%s failed' % what
        with self._command_lock:
            self.notice = ('%s didn\'t work: %s' % (what, msg[:300] or 'no answer from the printer'), True,
                           time.monotonic(), kind, kw.get('filename'), short, key, not transport)

    def _query(self, objs, timeout=6):
        q = '&'.join(urllib.parse.quote(k) + ('=' + ','.join(v) if v else '') for k, v in objs.items())
        return _req('/printer/objects/query?' + q, timeout=timeout)['result']['status']

    def _gcode(self, script, timeout=30):
        _req('/printer/gcode/script', 'POST', {'script': script}, timeout=timeout)

    def _slot_info_status(self, fields, timeout):
        return _merge_status({}, payload.mapping(self._query(fields, timeout=timeout)), fields)

    def _apply_slot_info(self, slot, rgb, material):
        if slot is None:
            raise MoonError('Choose a slot from 1 to 4')
        if rgb is None:
            raise MoonError('Choose a valid filament colour')
        if not isinstance(material, str) or material not in _GRADES:
            raise MoonError('Choose a known filament material')
        if not self._ace_motion_lock.acquire(blocking=False):
            raise MoonError('Wait for the ACE to finish moving')
        try:
            editable, reason = self.slot_info_editable(slot)
            if not editable:
                raise MoonError(reason)
            self._write_slot_info(slot, rgb, material)
        finally:
            self._ace_motion_lock.release()

    def _write_slot_info(self, slot, rgb, material):
        try:
            state = self._slot_info_status(SLOT_INFO_FIELDS, timeout=2)
        except (MoonError, OSError, KeyError, TypeError, ValueError, RecursionError) as error:
            raise MoonError('Could not check the current ACE slot') from error
        reason = _slot_info_block(state, slot)
        if reason:
            raise MoonError(reason)
        if _slot_info_matches(state, slot, rgb, material):
            return
        try:
            _req(SLOT_INFO_PATH, 'POST', timeout=2, json_body={
                'id': 0, 'index': slot, 'color': dict(zip('RGB', rgb)), 'type': material,
            })
        except MoonError as error:
            raise MoonError('The printer rejected the filament settings') from error
        except OSError:
            # The request may have been applied before its acknowledgement was lost.
            # Always use readback and never send the write again automatically.
            pass
        deadline = time.monotonic() + SLOT_INFO_READBACK
        while (left := deadline - time.monotonic()) > 0:
            try:
                state = self._slot_info_status(SLOT_INFO_READ_FIELDS, timeout=min(left, 1))
                if _slot_info_matches(state, slot, rgb, material):
                    return
            except (MoonError, OSError, KeyError, TypeError, ValueError, RecursionError):
                pass
            time.sleep(min(SLOT_INFO_INTERVAL, max(0, deadline - time.monotonic())))
        raise MoonError('The ACE did not confirm the new colour and material')

    def _set_ttg(self, ttg):
        """Tool-to-slot map for the next print. Rinkhals ignores a bad or too-early map silently, so
        only send it when it differs, then read it back."""
        want = [int(x) for x in ttg]
        for attempt in range(2):
            cur = list((self._query({'mmu': ['ttg_map']}).get('mmu') or {}).get('ttg_map') or [])
            if cur[:len(want)] == want:
                return
            if attempt:
                time.sleep(2.5)    # e.g. just after a map reset, Rinkhals ignores updates for 2 s
            self._gcode('MMU_TTG_MAP MAP=' + ','.join(map(str, want)), timeout=15)
            time.sleep(.5)
        cur = list((self._query({'mmu': ['ttg_map']}).get('mmu') or {}).get('ttg_map') or [])
        if cur[:len(want)] != want:
            raise MoonError('the ACE didn\'t take the slot choice, so the print wasn\'t started')

    def _filament(self, gate, cool, recovering=False):
        """MMU_LOAD / MMU_UNLOAD heat the nozzle themselves and report success even when they fail,
        so check the result from the ACE state, and cool the nozzle afterwards if it was off."""
        with self._ace_motion_lock:
            status = self._query({'print_stats': PAUSE_STATS, 'mmu': ['gate', 'gate_status', 'reason_for_pause']})
            if (not filament_allowed(status, gate, slot_hint=getattr(self, 'runout_slot', None)) or
                    recovering != (status['print_stats']['state'] == 'paused')):
                raise MoonError('Filament controls are locked for this print state')
            try:
                self._gcode(('MMU_LOAD GATE=%d' % gate) if gate is not None else 'MMU_UNLOAD', timeout=420)
            finally:
                if cool:
                    try:
                        self._gcode('M104 S0', timeout=15)
                    except Exception as e:
                        log.error('cool after filament op: %s', e)
            mmu = payload.mapping(self._query({'mmu': ['gate', 'filament']}).get('mmu'))
            g = mmu.get('gate')
            filament = (payload.text(mmu.get('filament'), 32) or '').casefold()
            # A missing filament reading cannot confirm a feed from the gate alone.
            if type(g) is not int or not filament:
                raise MoonReplyError('Invalid filament readback')
            if gate is not None and (g != gate or filament != 'loaded'):
                raise MoonError('the filament didn\'t reach the toolhead (check the spool and the ACE)')
            if gate is None and isinstance(g, int) and g >= 0:
                raise MoonError('slot %d is still in the toolhead' % (g + 1))

    def _job_loop(self, q):
        _lower_worker_priority()
        while True:
            kind, kw, key, command = q.get()
            what = kw.pop('what', kind)
            priority_job = kw.pop('_priority_job', None)
            failed = False
            try:
                if kind == 'gcode':
                    try:
                        for sc in kw.get('scripts') or [kw['script']]:
                            self._gcode(sc, timeout=kw.get('timeout', 30))
                    finally:
                        for sc in kw.get('after') or []:   # e.g. back to absolute moves even if a jog failed
                            self._gcode(sc, timeout=15)
                elif kind in URGENT:
                    if kind == 'resume' and not self.resume_allowed(
                            self.state, runout_hold=kw.pop('runout_hold', None)):
                        raise MoonError('Wait for filament to stop moving and check the Resume guidance')
                    _req('/printer/print/' + kind, 'POST', timeout=30)
                elif kind == 'start':
                    if kw.get('ttg'):
                        self._set_ttg(kw['ttg'])
                    # Rinkhals hands the start to the firmware over MQTT and waits up to 30 s for the verdict
                    _req('/printer/print/start', 'POST', {'filename': kw['filename']}, timeout=75)
                elif kind == 'filament':
                    recovery = self._runout
                    gate = kw.get('gate')
                    self._filament(gate, kw.get('cool'), kw.get('recovering', False))
                    if kw.get('recovering') and recovery:
                        if gate is None:
                            self._fed_runout = None
                            if loaded_gate(self.state.get('mmu') or {}) == recovery[0]:
                                self._unfed_runout = recovery[3]
                        elif gate == recovery[0]:
                            self._fed_runout = recovery[3]
                            self._unfed_runout = None
                elif kind == 'slot_info':
                    self._apply_slot_info(kw['slot'], kw['rgb'], kw['material'])
                elif kind == 'versions':
                    self._read_versions()
                elif kind == 'dryer':
                    self._gcode(kw['script'])
                    time.sleep(3)
                    d = ((self._query({'mmu_machine': ['unit_0']}).get('mmu_machine') or {}).get('unit_0') or {})
                    state = d.get('dryer_status')
                    if not isinstance(state, str):
                        raise MoonReplyError('Invalid dryer readback')
                    on = state not in ('stop', '')
                    if on != kw['on']:
                        raise MoonError('the ACE didn\'t %s' % ('start drying' if kw['on'] else 'stop drying'))
                elif kind == 'light':
                    self._apply_light(command, kw.pop('after_light'))
                elif kind == 'firmware_restart':
                    _req('/printer/firmware_restart', 'POST')
                elif kind == 'refresh':
                    self._schedule_refresh('files')
                elif kind == 'delete':
                    p = kw['path']
                    if p.lower().endswith('.gcode.3mf'):
                        full = os.path.join(GCODES, p)
                        os.remove(full)
                        acm = full[:-len('.gcode.3mf')] + '.acm'
                        if os.path.exists(acm):
                            os.remove(acm)
                    else:
                        _req('/server/files/gcodes/' + urllib.parse.quote(p), 'DELETE')
                    self._schedule_refresh('files')
                if kind != 'light':
                    log.info('sent %s %s', kind, kw)
                if kw.get('done'):
                    self.notice = (kw['done'], False, time.monotonic())
            except Exception as e:
                failed = True
                if kind == 'slot_info':
                    command.error = str(e) if isinstance(e, MoonError) else 'Could not save the filament settings'
                if kind == 'light' and not isinstance(e, MoonError):
                    with self._command_lock:
                        self._light_ack = None
                self._command_error(key, kind, what, kw, e)
            finally:
                if kind == 'light':
                    self._schedule_light_check(command)
                if priority_job is not None:
                    with self._priority_lock:
                        self.priority_until = time.monotonic() + PRIORITY_STATUS_GRACE
                        self._priority_jobs.discard(priority_job)
                self._finish_command(key, command, failed, kw.get('tag'))
