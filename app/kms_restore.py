"""Restore the recorded fbcon route after the supervised UI exits."""
import os
import sys

from kms_display import DRM_ERRORS, Display, recovery_path


BACKLIGHT = '/sys/class/backlight/backlight/brightness'


def set_backlight(value):
    try:
        with open(BACKLIGHT, 'w') as brightness:
            brightness.write(str(value))
    except OSError:
        pass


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
