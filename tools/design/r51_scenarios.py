"""Additional host-only proof for the r5.1 design delta."""
import os
import sys

os.environ['KOBRA_CAPTURE_ROUND'] = 'r51'
from r5_scenarios import fake, host, shot, tap_expected  # noqa: E402
from r4_scenarios import print_state  # noqa: E402


def extras():
    fake()
    tap_expected(52, 284, 'controls')
    tap_expected(386, 96, '24-controls-move')
    print('remember_posts')
    print('press 265 264')
    print('wait .12')
    print('release')
    print('mark_time')
    shot('83-disabled-jog-first-pulse')
    print('wait_until .15')
    shot('84-disabled-jog-first-rest')
    print('wait_until .29')
    shot('85-disabled-jog-second-pulse')
    print('wait_until .46')
    shot('86-disabled-jog-final-rest')
    print('assert_no_posts')
    fake(versions=True)
    tap_expected(52, 438, '87-settings-versions')
    shot('87-settings-versions')
    for state, number in (('printing', 88), ('paused', 89)):
        status = print_state(state)
        status['mmu']['gate_color'] = ['f5f5f5', '5479e6', '949aa2', 'dd66ac']
        fake(status=status)
        if state == 'printing':
            tap_expected(76, 34, '35-home-printing')
            tap_expected(52, 124, '88-filament-printing-blue')
        shot(f'{number}-filament-{state}-blue')


if __name__ == '__main__':
    {'host': host, 'extras': extras}[sys.argv[1]]()
