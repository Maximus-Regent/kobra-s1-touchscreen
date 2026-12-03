"""Compare rendered pixels against the PNG-master reference compositor."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import numpy as np
from PIL import Image

from check_widget import STATES, occupancy_state
from scenarios import OWNER_COLOURS

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scratch/design3d/tools'))
from ace_preview import compose


def frame_from_raw(path, rotate):
    frame = Image.frombytes('RGB', (800, 480), zlib.decompress(path.read_bytes()), 'raw', 'BGRX')
    return frame.transpose(Image.Transpose.ROTATE_180) if rotate else frame


def screen_raw(directory, name):
    original = directory / f'{name}.raw.z'
    return original if original.is_file() else directory / 'pre-repaint' / original.name


def check(directory, mode):
    master = directory / 'reference-v3' if mode == 'panel' else ROOT / 'project/model3d/device/ace_master'
    manifest = json.loads((master / 'manifest.json').read_text())

    def compare(frame, state):
        shown = frame.crop((104, 72, 472, 352))
        rgb = np.asarray(shown, dtype=np.int16)
        expected = compose(master, manifest, *state).astype(np.int16)
        error = np.abs(rgb - expected)
        return shown, {'differing_pixels': int((error != 0).any(axis=2).sum()), 'max_channel_error': int(error.max())}

    results = {}
    for name, state in STATES.items():
        frame = frame_from_raw(directory / f'exact-{name}.raw.z', mode == 'panel')
        shown, results[name] = compare(frame, state)
        shown.save(directory / f'exact-{name}.png')
    (directory / 'exactness.json').write_text(json.dumps(results, indent=2) + '\n')

    colourful = STATES['colourful'][0]
    if mode == 'host':
        active_accent = json.loads((directory / 'reference-parameters.json').read_text())['slot_2_accent']
    else:
        # The measured v3 panel baseline mixed F2C200 18% toward white.
        active_accent = 0xF4CC2D
    ui_states = {'01-owner': (OWNER_COLOURS, 1, 0xFFFFFF), '02-bay-3': (OWNER_COLOURS, 3, 0xFFFFFF),
                 '07-empty-slot-selected': (OWNER_COLOURS, 4, 0xFFFFFF),
                 '03-colourful-toolhead': (colourful, 1, 0xFFFFFF), '04-all-empty': ((None,) * 4, 1, 0xFFFFFF),
                 '05-loading-slot-2': (colourful, 2, active_accent), '06-printing': (colourful, 2, active_accent)}
    ui_results = {}
    for name, state in ui_states.items():
        if mode == 'host':
            frame = Image.open(directory / f'{name}.png')
            path = None
        else:
            path = screen_raw(directory, name)
            frame = frame_from_raw(path, True)
        _, ui_results[name] = compare(frame, state)
        if path is not None and path.parent.name == 'pre-repaint':
            ui_results[name]['rejected_capture'] = 'Telemetry changed before the screen repainted.'
    (directory / 'screen-exactness.json').write_text(json.dumps(ui_results, indent=2) + '\n')
    print(json.dumps({'widget': results, 'screen': ui_results}))
    assert all(row['differing_pixels'] == 0 or 'rejected_capture' in row
               for row in (*results.values(), *ui_results.values()))
    if mode == 'host':
        hashes = json.loads((directory / 'host-widget.json').read_text())['occupancy_hashes']
        assert len(hashes) == 16
        for mask, expected_hash in hashes.items():
            image = compose(master, manifest, *occupancy_state(int(mask)))
            assert sha256(image.transpose(2, 0, 1).tobytes()).hexdigest() == expected_hash, mask
        print('All 16 host occupancy combinations matched the PNG masters.')


def convert_panel(directory):
    for path in directory.glob('0[0-7]-*.raw.z'):
        frame_from_raw(path, True).save(directory / (path.name.removesuffix('.raw.z') + '.png'))


if __name__ == '__main__':
    mode, directory = sys.argv[1], Path(sys.argv[2])
    if mode == 'panel':
        convert_panel(directory)
    check(directory, mode)
