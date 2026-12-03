"""Adapt Render's synthetic LVGL replay to the app's pointer factory."""

from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
source = source.replace("FLUSHED = [0]", "FLUSHED = [0]\nraw_contact = [False, False]")
source = source.replace(
    '    data.state = 1 if touch[\'down\'] else 0',
    """    if touch['down'] and not raw_contact[0]:
        raw_contact[1] = app.wake_on_press()
    raw_contact[0] = touch['down']
    data.state = int(touch['down'] and not raw_contact[1])""")
source = source.replace('app = M.App()', """from types import SimpleNamespace
M.App.create_pointer = lambda self: SimpleNamespace(indev=fake_evdev(lv.INDEV_TYPE.POINTER, None))
app = M.App()""")
source = source.replace('        lv.timer_handler()\n', '''        lv.timer_handler()
        if getattr(app, '_wake_pending', False):
            app._wake_pending = False
            app.show_bright_frame()
''')
path.write_text(source)
