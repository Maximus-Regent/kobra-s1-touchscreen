"""Map Moonraker status to the native printer-screen face compositor."""
import ctypes as c
from functools import lru_cache
import json
import logging
import math
from pathlib import Path
import zlib

from print_eta import heat_percent, print_percent


HOME = Path(__file__).resolve().parent
FRONT_SIZE = (200, 120)
# A hard cap on the combined footprints, including the full-size front.
# At the cap the composed atlas costs 240 KiB and the progress track 80 KiB.
MAX_FACE_TEXELS = 80 * 1024
FACE_ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, MemoryError, zlib.error)
log = logging.getLogger('ui.hero')


@lru_cache(maxsize=8)
def _log_fallback(directory, reason):
    log.warning('Using previous Home status face bank in %s: %s', directory, reason)


def _number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else 0.0
    except (ValueError, TypeError, OverflowError):
        return 0.0


def printer_face_status(snapshot, *, accent=None, target=None, runout=False):
    """Return a hashable state, displayed value, progress, and optional r5 accent."""
    webhook = (snapshot.get('webhooks') or {}).get('state')
    if not snapshot.get('online') or webhook == 'startup':
        return 'offline', 0, 0, None
    stats = snapshot.get('print_stats') or {}
    state = stats.get('state')
    if webhook not in (None, 'ready') or (state == 'error' and not runout):
        return 'error', 0, 0, None
    if state in ('paused', 'error'):
        return ('runout' if runout else 'paused'), 0, 0, None
    fraction = _number((snapshot.get('virtual_sdcard') or {}).get('progress') or
                       (snapshot.get('display_status') or {}).get('progress') or stats.get('progress'))
    extruder = snapshot.get('extruder') or {}
    temperature = _number(extruder.get('temperature'))
    target = _number(extruder.get('target') if target is None else target)
    heating = target > 0 and extruder.get('temperature') is not None and temperature < target - 3
    if heating and (state != 'printing' or fraction <= 0):
        ratio = max(0, min(1, temperature / target))
        return 'heating', max(0, round(temperature)), heat_percent(ratio), None
    if state == 'printing':
        percent = print_percent(max(0, min(1, fraction)))
        return 'printing', percent, percent, accent
    return 'ready', 0, 0, None


def display_status_text(status, *, compact=False):
    state, value, _, _ = status
    if state == 'printing' and not compact:
        return f'Printing {value}%'
    if state == 'heating' and not compact:
        return f'Heating {value}°'
    return state.title()


def _pointer(data):
    return c.addressof(c.c_uint8.from_buffer(data))


class FaceTexture:
    def __init__(self, directory=HOME / 'status_faces', native=HOME / 'libhero_display.so'):
        self.root = Path(directory)
        lib = c.CDLL(str(native))
        self.native_face = lib.hero_display_compose
        self.native_face.argtypes = [c.c_void_p] * 4 + [c.c_uint] * 5
        self.native_face.restype = None
        self.native_gather = lib.hero_display_project
        self.native_gather.argtypes = [c.c_void_p] * 4 + [c.c_uint] * 3
        self.native_gather.restype = None
        self.shed()
        self.preferred = (self.root / 'taper.json').is_file()
        if self.preferred:
            try:
                self._load_bank('taper.json', 'taper.bin')
                return
            except FACE_ERRORS as error:
                self._warn_fallback(error)
        self._load_bank('manifest.json', 'faces.bin')

    def _load_bank(self, manifest, archive):
        data = json.loads((self.root / manifest).read_text(encoding='utf-8'))
        sizes = data['footprints']
        poses = data['pose_footprints']
        if (data['colors']['BG'] != 0 or not 1 <= len(sizes) <= 16
                or tuple(sizes[-1]) != FRONT_SIZE
                or any(len(size) != 2 or any(type(side) is not int for side in size)
                       or (tuple(size) != FRONT_SIZE and not all(2 <= side <= 128 for side in size))
                       for size in sizes)
                or any(type(index) is not int or not 0 <= index < len(sizes) for index in poses)):
            raise ValueError('invalid status face footprints or background')
        area = sum(w * h for w, h in sizes)
        if area > MAX_FACE_TEXELS:
            raise ValueError('status footprints exceed the texture budget')
        footprints = []
        offset = 0
        for w, h in sizes:
            footprints.append((offset, w, h))
            offset += w * h * 3
        self.area = area
        self.poses = tuple(footprints[index] for index in poses)
        self.front = footprints[-1]
        self.masks, self.colors, self.tokens = data['masks'], data['colors'], data['tokens']
        self.track_name = data['progress_track']
        self.track_colour = self.colors[data['track']]
        self.max_temp = data['max_temp']
        self.archive = (self.root / archive).open('rb')

    def _warn_fallback(self, error):
        self.preferred = False
        _log_fallback(self.root, str(error))

    @property
    def cached_bytes(self):
        return (len(self.texture) if self.texture is not None else 0) + (
            len(self.track) if self.track is not None else 0)

    def shed(self):
        # Only the projected tile is bound to LVGL. These buffers are inputs.
        self.texture = self.track = self.status = self.address = None

    def close(self):
        self.archive.close()
        self.shed()

    def _mask(self, name):
        offset, size = self.masks[name]
        if not 0 < size <= self.area + 4096 or offset < 0:
            raise ValueError('invalid status mask index')
        self.archive.seek(offset)
        encoded = self.archive.read(size)
        inflater = zlib.decompressobj()
        mask = bytearray(inflater.decompress(encoded, self.area + 1))
        if len(encoded) != size or len(mask) != self.area or not inflater.eof or inflater.unused_data:
            raise ValueError('invalid status mask payload')
        return mask

    def prepare(self, status):
        if status == self.status:
            return
        try:
            self._compose(status)
        except FACE_ERRORS as error:
            if not self.preferred:
                raise
            self._warn_fallback(error)
        else:
            return
        self.close()
        self._load_bank('manifest.json', 'faces.bin')
        self._compose(status)

    def _compose(self, status):
        state, value, progress, accent = status
        if state == 'printing':
            shape, text = f'arc/{progress}', f'percent/{value}'
        elif state == 'heating':
            shape, text = f'arc/{progress}', f'temp/{min(value, self.max_temp)}'
        else:
            shape, text = f'shape/{state}', f'word/{state}'
        shape, text = self._mask(shape), self._mask(text)
        track = None
        if state in ('printing', 'heating'):
            if self.track is None:
                self.track = self._mask(self.track_name)
            track = _pointer(self.track)
        colour = accent if state == 'printing' and accent is not None else self.colors[self.tokens[state]]
        if self.texture is None:
            self.texture = bytearray(self.area * 3)
            self.address = _pointer(self.texture)
        self.native_face(self.address, track, _pointer(shape), _pointer(text), self.area,
                         self.track_colour, colour, self.colors['TX'],
                         102 if state == 'offline' else 255)
        self.status = status

    def gather(self, output, gain, uv, pixels, pose):
        offset, width, height = self.poses[pose] if pose < len(self.poses) else self.front
        self.native_gather(_pointer(output), _pointer(gain), _pointer(uv), self.address + offset,
                           pixels, width, height)
