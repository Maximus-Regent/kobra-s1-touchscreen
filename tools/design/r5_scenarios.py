"""Round 5 full host matrix and the focused panel sign-off sequence."""
import os
import sys

os.environ.setdefault('KOBRA_CAPTURE_ROUND', 'r5')
os.environ.setdefault('KOBRA_CAPTURE_DIR', '/unused')
from r4_fixture import DARK_FILE, OWNER_FILE, THREE_TOOL  # noqa: E402
from r4_scenarios import (browse, fake, finish, print_state, printing, shot, system, tap_expected)  # noqa: E402


def load(temperature, **config):
    fake(busy=True, status={'extruder': {'temperature': temperature, 'target': 220}}, **config)


def feed_frames():
    for first, name, color in ((65, 'yellow', 'f4cc2d'), (68, 'orange', 'ef9022'), (71, 'black', '0b0b0b')):
        status = print_state('printing')
        status['mmu']['gate_color'] = ['f5f5f5', color, '949aa2', '5479e6']
        fake(status=status)
        tap_expected(52, 44, '35-home-printing')
        tap_expected(604, 274, '31-printing')
        shot(f'{first + 1}-{name}-print-feeding')
        tap_expected(76, 34, '35-home-printing')
        shot(f'{first}-{name}-home-feeding')
        tap_expected(52, 124, '36-filament-printing')
        shot(f'{first + 2}-{name}-filament-feeding')


def host_edges():
    fake(files=[DARK_FILE], four_pla=True, dark_dots=True)
    tap_expected(52, 204, '74-files-four-dark-dots')
    shot('74-files-four-dark-dots')
    fake(files=[OWNER_FILE, THREE_TOOL], four_pla=True)
    tap_expected(228, 208, '79-start-filename-apostrophe')
    shot('79-start-filename-apostrophe')
    tap_expected(176, 32, '81-files-three-filament-chip')
    shot('81-files-three-filament-chip')
    tap_expected(452, 208, '80-start-three-filaments')
    shot('80-start-three-filaments')
    fake()
    tap_expected(52, 124, '19-filament')
    load(140)
    load(180)
    load(220)
    fake(busy=True, feeding_elapsed=60, status={'extruder': {'temperature': 220, 'target': 220}})
    shot('77-filament-feeding-cap')
    fake()
    shot('78-filament-load-completed')
    fake(busy=True, status={'extruder': {'temperature': 225, 'target': 0},
                            'mmu': {'gate_temperature': [240, 220, 220, 220]}})
    shot('82-filament-feeding-already-hot')


def begin_start():
    fake(post_error='The printer rejected the job.', post_delay=22,
         status={'heater_bed': {'temperature': 41, 'target': 60}})
    tap_expected(52, 44, '02-home')
    tap_expected(604, 274, '10-start-normal')
    tap_expected(336, 428, '54-home-pending-start')
    shot('54-home-pending-start')


def start_phases():
    begin_start()
    fake(status={'heater_bed': {'temperature': 60, 'target': 60}, 'display_status': {'message': 'Bed leveling'}})
    shot('75-home-leveling')
    fake(status={'heater_bed': {'temperature': 60, 'target': 60}, 'mmu': {'action': 'Loading'}})
    shot('76-home-loading-filament')


def edges():
    host_edges()
    start_phases()
    fake(status=print_state('printing'))
    tap_expected(76, 34, '35-home-printing')
    feed_frames()


def host():
    browse()
    printing()
    finish()
    system()
    edges()


def panel():
    fake()
    tap_expected(52, 204, '04-files')
    shot('04-files')
    fake(four_pla=True)
    shot('07-files-four-dots-no-petg')
    tap_expected(228, 380, '55-start-four-filaments')
    shot('55-start-four-filaments')
    tap_expected(176, 32, 'files')
    fake()
    tap_expected(452, 210, 'start-any')
    tap_expected(424, 340, 'picker')
    tap_expected(326, 218, 'mismatch-start')
    tap_expected(176, 32, '58-files-mismatch-chip')
    shot('58-files-mismatch-chip')
    tap_expected(670, 207, '13-start-problem')
    tap_expected(440, 340, '11-slot-picker')
    tap_expected(176, 218, '14-start-anyway')
    shot('14-start-anyway')

    fake(status={'mmu': {'gate': 1}})
    tap_expected(52, 44, '63-home-loaded')
    shot('63-home-loaded')
    tap_expected(52, 124, '19-filament')
    load(140)
    load(180)
    load(220)
    shot('60-filament-feeding')
    fake()
    begin_start()

    fake(status=print_state('printing', duration=30, progress=0, layer=0, heating=True))
    shot('29-print-heating')
    fake(status=print_state('printing', duration=40, progress=0, layer=0))
    shot('30-print-starting')
    fake(status=print_state('printing'))
    tap_expected(76, 34, '35-home-printing')
    tap_expected(52, 204, 'files')
    tap_expected(228, 208, '40-start-printer-busy')
    shot('40-start-printer-busy')
    tap_expected(52, 44, '35-home-printing')
    tap_expected(604, 274, '31-printing')
    fake(status=print_state('paused', 2460, .39, 49,
                            'Filament ran out on slot 2. Load a new spool into the ACE, then tap Resume.'))
    shot('57-paused-runout')
    tap_expected(76, 34, 'home-printing-any')
    feed_frames()

    fake()
    fake(down=True)
    print('wait 3')
    shot('48-offline')
    if os.environ.get('KOBRA_R4_HOST'):
        fake(down=True, offline_elapsed=46)
    else:
        print('wait 43')
    shot('49-offline-long')


if __name__ == '__main__':
    {'host': host, 'edges': edges, 'panel': panel}[sys.argv[1]]()
