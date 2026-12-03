#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d /tmp/touch-feel-motion.XXXXXX)
trap 'rm -f "$work/check.py"; rmdir "$work"' EXIT
# Same retained-view adaptations as scratch/integ/verify-host.sh.
sed -e '/class FakeMoon:/a\    set_touching = refresh_files_on_open = lambda *args: None' \
    -e '/    def __getattr__(self, key):/i\    def monotonic_ns(self):\n        return round(self.now * 1e9)\n' \
    -e 's/app\.render_queued/app.render_pending/g' \
    -e 's/app\.scr is not before/app.scr is before/g' \
    -e "s/\(app.cache\['pct'\] == \)'\([0-9]*\)%'/\1\2/g" \
    -e "/^old_marker = marker()/i app.moon.state['virtual_sdcard'] = {'progress': .51}\napp.tick()\nadvance(24)" \
    -e '/^pointer = /a raw_contact = [False, False]' \
    -e '/^    data.point.x, data.point.y, data.state = pointer/c\    x, y, down = pointer\n    if down and not raw_contact[0]:\n        raw_contact[1] = app.wake_on_press()\n    raw_contact[0] = bool(down)\n    data.point.x, data.point.y, data.state = x, y, int(down and not raw_contact[1])' \
    -e '/^lv.evdev_create = create_touch/a\from types import SimpleNamespace\nui.App.create_pointer = lambda self: SimpleNamespace(indev=create_touch(lv.INDEV_TYPE.POINTER, None))' \
    -e 's/app\.toast_tick(clock.monotonic())/app.toast_tick(clock.monotonic(), app.pending_kind())/' \
    ../motion/check_desktop.py >"$work/check.py"
PYTHONPATH=app:/home/z/design-host/pylv /home/z/venv-design/bin/python "$work/check.py" >evidence/motion.log
sed -n '/^Native LVGL checks passed/p' evidence/motion.log
PYTHONPATH=app:/home/z/design-host/pylv /home/z/venv-design/bin/python \
    ../../integ/check-startup-pointer.py >evidence/pointer.log
tail -n 3 evidence/pointer.log
