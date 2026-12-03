"""Restore the recorded fbcon route after the supervised UI exits."""
import os
from pathlib import Path
import sys

from kms_display import DRM_ERRORS, Display, recovery_path


BACKLIGHT = '/sys/class/backlight/backlight/brightness'


def backlight_can_ramp():
    panel = Path(BACKLIGHT).parent
    try:
        maximum, power, requested, actual = (
            int((panel / name).read_text())
            for name in ('max_brightness', 'bl_power', 'brightness', 'actual_brightness'))
        return maximum == 255 and power == 0 and 0 < requested == actual <= maximum
    except (OSError, ValueError):
        return False


def set_backlight(value):
    try:
        with open(BACKLIGHT, 'w') as brightness:
            brightness.write(str(value))
    except OSError:
        return False
    return True


def restore_console():
    if not recovery_path().is_file():
        return
    device = Display(recovering=True)
    try:
        device.restore()
    finally:
        os.close(device.fd)


if __name__ == '__main__':
    set_backlight(255)
    try:
        restore_console()
    except (*DRM_ERRORS, ValueError) as error:
        print(f'kobra-ui: cannot restore fbcon: {error}', file=sys.stderr)
        sys.exit(1)
