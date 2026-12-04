"""Map Moonraker status to the native printer-screen face compositor."""
import ctypes as c
import json
import math
from pathlib import Path
import zlib

from print_eta import heat_percent, print_percent


TEXTURE = (200, 120)
AREA = TEXTURE[0] * TEXTURE[1]
HOME = Path(__file__).resolve().parent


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
        self.native_face = lib.hero_display_face_with_track
        self.native_face.argtypes = [c.c_void_p] * 4 + [c.c_uint] * 4
        self.native_face.restype = None
        self.native_gather = lib.hero_display_gather
        self.native_gather.argtypes = [c.c_void_p] * 4 + [c.c_uint]
        self.native_gather.restype = None
        data = json.loads((self.root / 'manifest.json').read_text(encoding='utf-8'))
        if tuple(data['size']) != TEXTURE or data['colors']['BG'] != 0:
            raise ValueError('invalid status face dimensions or background')
        self.masks, self.colors, self.tokens = data['masks'], data['colors'], data['tokens']
        self.track_name = data['progress_track']
        self.track_colour = self.colors[data['track']]
        self.track = None
        self.max_temp = data['max_temp']
        self.status = None
        self.texture = bytearray(AREA * 3)
        self.address = _pointer(self.texture)
        self.archive = (self.root / 'faces.bin').open('rb')

    def close(self):
        self.archive.close()

    def _mask(self, name):
        offset, size = self.masks[name]
        if not 0 < size <= AREA + 4096 or offset < 0:
            raise ValueError('invalid status mask index')
        self.archive.seek(offset)
        encoded = self.archive.read(size)
        inflater = zlib.decompressobj()
        mask = bytearray(inflater.decompress(encoded, AREA + 1))
        if len(encoded) != size or len(mask) != AREA or not inflater.eof or inflater.unused_data:
            raise ValueError('invalid status mask payload')
        return mask

    def prepare(self, status):
        if status == self.status:
            return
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
        self.native_face(self.address, track, _pointer(shape), _pointer(text), self.track_colour,
                         colour, self.colors['TX'],
                         102 if state == 'offline' else 255)
        self.status = status

    def gather(self, output, gain, uv, pixels):
        self.native_gather(_pointer(output), _pointer(gain), _pointer(uv), self.address, pixels)
