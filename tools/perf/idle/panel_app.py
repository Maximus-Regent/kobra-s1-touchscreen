"""Add a harmless visual touch target to an isolated panel test app."""
import os
from pathlib import Path
import signal

import main as ui


def begin():
    runtime = Path('/tmp/idle')
    if hasattr(ui, 'stop_requested'):
        signal.signal(signal.SIGTERM, ui.stop_requested)
    app = ui.App()
    original = app.activate_view

    def view(screen):
        original(screen)
        (runtime / 'view').write_text(screen.key[1])

    app.activate_view = view
    (runtime / 'view').write_text(app.view[1])
    last_frame = None

    def painted(_):
        nonlocal last_frame
        name = app.view[1]
        if name != last_frame:
            (runtime / 'frame').write_text(name)
            last_frame = name

    ui.widget_event(app.disp, painted, ui.lv.EVENT_CODE.REFR_READY)
    original_hidden = app.refresh_hidden

    def hidden(now):
        original_hidden(now)
        if not app.prebuild_views and not (runtime / 'warm').exists():
            (runtime / 'warm').touch()

    app.refresh_hidden = hidden
    ui.button(ui.lv.layer_top(), 710, 402, 80, 70, 'Test',
              cb=lambda: (runtime / 'clicks').write_text('click\n'))
    (runtime / 'app.pid').write_text(str(os.getpid()))
    app.run()


if __name__ == '__main__':
    begin()
