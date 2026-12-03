"""State overlays shared by the host and panel Filament capture drivers."""
import json
import sys


def config(colors, mats, occupied, gate=-1):
    return {'status': {'mmu': {'gate_color': colors, 'gate_material': mats, 'gate_status': occupied, 'gate': gate}}}


OWNER_COLOURS = (0xF2F2EE, 0x9EA6B4, 0x212721, None)
OWNER = config(['f2f2ee', '9ea6b4', '212721', '000000'], ['PETG', 'PLA', 'PLA', 'PLA'], [1, 1, 1, 0])
COLOURFUL = config(['e53935', 'f2c200', '000000', '2e7d32'], ['PLA', 'PETG', 'PLA', 'ABS'], [1, 1, 0, 1], 1)
EMPTY = config(['000000'] * 4, ['PLA'] * 4, [0] * 4)
LOADING = {'busy': True, 'status': {**COLOURFUL['status'], 'mmu': {**COLOURFUL['status']['mmu'], 'gate': -1},
                                  'extruder': {'temperature': 102, 'target': 215}}}
PRINTING = {'status': {**COLOURFUL['status'],
                       'print_stats': {'state': 'printing', 'filename': 'Base plinth (top face down).gcode',
                                       'print_duration': 2400, 'info': {'current_layer': 48, 'total_layer': 119}},
                       'display_status': {'progress': .38}}}


def host_script():
    def fake(settings, wait=2.3):
        print('fake', json.dumps(settings))
        print('wait', wait)

    fake(OWNER)
    print('shot 00-home\ntap 48 125\nshot 01-owner\ntap 332 242\nshot 02-bay-3')
    print('tap 635 320\nshot 07-empty-slot-selected\ntap 635 104')
    fake(COLOURFUL)
    print('shot 03-colourful-toolhead')
    fake(EMPTY)
    print('shot 04-all-empty')
    fake(LOADING)
    print('shot 05-loading-slot-2\ntap 332 242\nshot check-loading-tap-disabled')
    fake(PRINTING)
    print('tap 76 32\ntap 48 125\nshot 06-printing\ntap 332 242\nshot check-printing-tap-disabled')


if __name__ == '__main__' and sys.argv[1:] == ['host']:
    host_script()
