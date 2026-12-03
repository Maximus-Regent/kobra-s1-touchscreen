"""Script deterministic states for the host renderer and the physical panel."""
import json
import os
import sys

os.environ.setdefault('KOBRA_CAPTURE_DIR', '/unused')
from r4_fixture import DEFAULT_FILES, FILE, ONE_TOOL  # noqa: E402

ROUND = os.environ.get('KOBRA_CAPTURE_ROUND', 'r4')


def fake(**overrides):
    print('fake ' + json.dumps(overrides, ensure_ascii=False))
    print('wait 2')


def tap(x, y, pause=0.8):
    print(f'tap {x} {y}')
    print(f'wait {pause}')


def shot(name):
    print(f'shot {ROUND}-{name}')


def tap_expected(x, y, name):
    print(f'tap_expected {x} {y} {ROUND}-{name}')


def hold(x, y, name):
    print(f'capture_hold {x} {y} {ROUND}-{name}')
    print('wait 0.8')


def print_state(state, duration=2400, progress=.38, layer=48, message='', heating=False):
    return {
        'print_stats': {'state': state, 'filename': FILE, 'print_duration': duration, 'message': message,
                        'info': {'current_layer': layer, 'total_layer': 119}},
        'virtual_sdcard': {'progress': progress}, 'display_status': {'progress': progress},
        'heater_bed': {'temperature': 41 if heating else 48 if state == 'complete' else 60, 'target': 60},
        'extruder': {'temperature': 140 if heating else 220, 'target': 220},
        'mmu': {'gate': 1},
    }


def browse():
    fake()
    print('wait 2')
    shot('02-home')
    fake(loading=True)
    tap(52, 204)
    shot('03-files-loading')
    fake()
    shot('04-files')
    tap(752, 96)
    shot('05-files-page-2')
    tap(190, 96)
    shot('06-files-a-to-z')
    tap(190, 96)
    fake(four_pla=True)
    shot('07-files-four-dots-no-petg')
    tap(228, 380)
    shot('55-start-four-filaments')
    tap(176, 32)
    fake(status={'mmu': {'gate_material': ['PETG', 'PLA', 'PLA', 'ABS'], 'gate_status': [1, 1, 1, 1]}})
    shot('08-files-abs')
    fake()
    tap(52, 44)
    hold(604, 276, '09-pressed-primary')
    shot('10-start-normal')
    fake(loading=True)
    shot('53-start-loading')
    fake()
    tap(440, 340)
    shot('11-slot-picker')
    tap(400, 340)
    hold(670, 428, '12-delete-hold')
    tap(52, 204)
    tap(670, 207)
    shot('13-start-problem')
    tap(440, 340)
    tap(176, 218)
    shot('14-start-anyway')
    hold(340, 428, '15-start-anyway-hold')
    browse_tail()


def browse_tail():
    fake(files=[f for f in DEFAULT_FILES if not f.startswith('White ABS')])
    shot('16-file-gone')
    tap(450, 428)
    fake(files=[])
    shot('17-files-empty')
    tap(52, 44)
    shot('18-home-empty')
    fake(files=[ONE_TOOL])
    tap(604, 276)
    shot('56-start-one-tool')
    fake(status={'mmu': {'gate': 1}})
    tap(52, 44)
    shot('63-home-loaded')
    fake()
    tap(52, 204)
    tap(452, 210)
    tap(424, 340)
    tap(326, 218)
    tap(176, 32)
    shot('58-files-mismatch-chip')
    tap(52, 124)
    shot('19-filament')
    tap(704, 190)
    shot('20-filament-empty-slot')
    tap(368, 190)
    fake(busy=True, status={'extruder': {'temperature': 140, 'target': 220}})
    shot('21-filament-loading')
    fake(busy=True, status={'extruder': {'temperature': 180, 'target': 220}})
    shot('59-filament-loading-progress')
    fake(busy=True, status={'extruder': {'temperature': 220, 'target': 220}})
    shot('60-filament-feeding')
    fake(status={'mmu_machine': {'unit_0': {'dryer_status': 'drying', 'dryer_target_temp': 45, 'dryer_remaining': 192}}})
    shot('22-dryer')
    fake(status={'mmu': {'gate_material': ['PETG', 'PLA', 'ABS', 'PLA']}})
    shot('64-dryer-three-materials')
    controls_tail()


def controls_tail():
    fake()
    tap_expected(52, 284, '23-controls-temperature')
    shot('23-controls-temperature')
    fake(status={'extruder': {'temperature': 100, 'target': 220}})
    print('wait 5')
    fake(status={'extruder': {'temperature': 108, 'target': 220}})
    print('wait 2')
    shot('62-controls-heating')
    fake()
    tap_expected(386, 96, '24-controls-move')
    shot('24-controls-move')
    tap(456, 173)
    shot('25-banner-one-line')
    fake(post_error='Must home axis first: 0.000 0.000 0.000 [0.000]')
    tap(222, 173)
    shot('26-error-card')
    tap(400, 360)
    tap(400, 440)
    fake()
    tap_expected(52, 438, '27-settings')
    shot('27-settings')


def printing():
    fake(post_error='The printer rejected the job.', post_delay=14,
         status={'heater_bed': {'temperature': 41, 'target': 60}})
    tap_expected(52, 44, '02-home')
    tap_expected(604, 274, '10-start-normal')
    tap_expected(336, 428, '54-home-pending-start')
    shot('54-home-pending-start')
    fake(post_error='The printer rejected the job.', post_delay=14,
         status={'heater_bed': {'temperature': 50, 'target': 60}})
    shot('61-home-pending-progress')
    print('wait 15')
    shot('28-start-error')
    fake(status=print_state('printing', duration=30, progress=0, layer=0, heating=True))
    shot('29-print-heating')
    fake(status=print_state('printing', duration=40, progress=0, layer=0))
    shot('30-print-starting')
    fake(status=print_state('printing'))
    shot('31-printing')
    tap_expected(522, 428, '32-tune')
    shot('32-tune')
    if os.environ.get('KOBRA_R4_HOST'):
        print('remember_frame')
        fake(status=print_state('printing', 2520, .44, 54))
        print('assert_frozen')
        fake(status=print_state('printing'))
    tap_expected(399, 314, '31-printing')
    tap(48, 215, pause=0.4)
    hold(690, 426, '33-stop-hold')
    fake(status=print_state('printing'),
         notice='Loaded into the toolhead. Printing continues.')
    shot('34-load-complete-banner')
    tap(400, 32)
    tap_expected(76, 34, '35-home-printing')
    shot('35-home-printing')
    tap_expected(52, 124, '36-filament-printing')
    shot('36-filament-printing')


def printing_tail():
    tap_expected(52, 284, 'controls')
    tap_expected(206, 96, '37-controls-temperature-printing')
    shot('37-controls-temperature-printing')
    tap_expected(386, 96, '38-controls-move-printing')
    shot('38-controls-move-printing')
    tap_expected(52, 438, '39-settings-printing')
    shot('39-settings-printing')
    print_outcomes()


def print_outcomes():
    tap_expected(52, 204, 'files')
    tap_expected(228, 208, '40-start-printer-busy')
    shot('40-start-printer-busy')
    tap_expected(52, 44, '35-home-printing')
    tap_expected(604, 274, '31-printing')
    fake(status=print_state('paused', 2460, .39, 49, 'Paused on the screen.'))
    shot('41-paused')
    fake(status=print_state('paused', 2460, .39, 49, 'Filament ran out on slot 2. Load a new spool into the ACE, then tap Resume.'))
    shot('57-paused-runout')
    fake(status=print_state('complete', 3923, 1, 119))
    shot('42-done')
    fake(status={**print_state('complete', 3923, 1, 119), 'heater_bed': {'temperature': 31, 'target': 0}})
    shot('43-done-cooled')
    tap(690, 428)
    fake(status=print_state('printing', 1800, .52, 60))
    fake(status=print_state('cancelled', 1830, .52, 60))
    shot('44-stopped')
    fake(status=print_state('printing', 600, .1, 12))
    fake(status=print_state('error', 610, .1, 12,
                            "Heater extruder not heating at expected rate. See the verify_heater section in Configuration reference."))
    shot('45-print-failed')


def finish():
    fake(status=print_state('printing'))
    tap(76, 34)
    printing_tail()


def resume():
    fake()
    tap_expected(52, 204, 'files')
    tap_expected(670, 207, '13-start-problem')
    browse_tail()
    printing()
    finish()
    system()


def resume_controls():
    controls_tail()
    printing()
    finish()
    system()


def system():
    fake(status={'webhooks': {'state': 'shutdown', 'state_message': 'MCU mcu shutdown: Timer too close. This often indicates that the host computer is overloaded. Check for other processes consuming excessive CPU time, high swap usage, disk errors, overheating, unstable voltage, or similar problems. Use FIRMWARE_RESTART after correcting the issue.'}})
    shot('46-printer-stopped')
    fake(status={'webhooks': {'state': 'startup'}})
    shot('47-startup')
    fake()
    fake(down=True)
    print('wait 3')
    shot('48-offline')
    if ROUND in ('r5', 'r51') and os.environ.get('KOBRA_R4_HOST'):
        fake(down=True, offline_elapsed=46)
    else:
        print('wait 43')
    shot('49-offline-long')
    fake()
    fake(fallback=True)
    shot('50-fallback')
    fake()
    tap_expected(200, 428, '02-home')
    fake(dim=True)
    print(f'wake 604 276 {ROUND}-51-wake-from-dim')
    print('wait 0.55')
    tap_expected(52, 204, '52-files-cjk')
    shot('52-files-cjk')


if __name__ == '__main__':
    group = sys.argv[1]
    groups = {'browse': browse, 'printing': printing, 'finish': finish, 'system': system}
    if group == 'all':
        for scenario in groups.values():
            scenario()
    elif group == 'resume':
        resume()
    elif group == 'resume-controls':
        resume_controls()
    else:
        groups[group]()
