"""Move tiles retained through the jog command's pending and reply updates."""

import lvgl as lv

from ui_type import S2, TX, TX3, box, text, ty


class JogTile:
    def __init__(self, parent, x, y, width, label, direction, button, move, show_busy):
        self.direction = direction
        self.pending = False

        def clicked():
            (show_busy if self.pending else move)()

        # Keep the subtitle in the flex column so changing it cannot move the hit area.
        self.button = button(parent, x, y, width, 72, label, size=22, sub=direction or 'Moving…', cb=clicked)
        self.subtitle = self.button.subtitle
        if direction is None:
            self.subtitle.add_flag(lv.OBJ_FLAG.HIDDEN)
        # The original busy button displays an empty progress track.
        self.track = box(self.button, 4, 62, width - 32, 4, bg=S2, r=2)
        self.track.add_flag(lv.OBJ_FLAG.IGNORE_LAYOUT | lv.OBJ_FLAG.HIDDEN)

    def update(self, pending):
        if pending == self.pending:
            return False
        self.pending = pending
        if pending:
            self.subtitle.set_text('Moving…')
            self.subtitle.remove_flag(lv.OBJ_FLAG.HIDDEN)
            self.track.remove_flag(lv.OBJ_FLAG.HIDDEN)
        else:
            if self.direction is None:
                self.subtitle.add_flag(lv.OBJ_FLAG.HIDDEN)
            else:
                self.subtitle.set_text(self.direction)
            self.track.add_flag(lv.OBJ_FLAG.HIDDEN)
        return True


def move_jog_rows(parent, width, printing, homed, home_hint, moon, show_busy, jog, tiles, button, tap):
    def unavailable():
        (show_busy if moon.busy.get('jog') else home_hint)()

    step_width = (width - 108 - 24) // 4
    for index, (axis, name, feed) in enumerate((('X', 'X', 6000), ('Y', 'Y', 6000), ('Z', 'Z · Bed', 600))):
        y = 88 + index * 84
        enabled = not printing and axis.lower() in homed
        text(parent, name, 0, y + ty(36, 'title'), 'title', TX if enabled else TX3, width=96)
        for column, step in enumerate((-10, -1, 1, 10)):
            x = 108 + column * (step_width + 8)
            label = ('%+d' % step).replace('-', '\u2212')
            direction = ('Bed up' if step < 0 else 'Bed down') if axis == 'Z' else None
            if enabled:
                key = ('jog', axis, step)
                tiles[key] = JogTile(parent, x, y, step_width, label, direction, button,
                                    lambda axis=axis, step=step, feed=feed, key=key: jog(axis, step, feed, key), show_busy)
            else:
                tile = button(parent, x, y, step_width, 72, label, 'dim', size=22, sub=direction)
                if not printing:
                    tap(tile, unavailable)


def refresh_jogs(tiles, command):
    for key, tile in tiles.items():
        if tile.update(bool(command(key))):
            yield tile.button
