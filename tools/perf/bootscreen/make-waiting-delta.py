"""Export the shared waiting composition after the r5 port and boot handoff."""
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parents[1] / 'integ/sprint-stack/design-r5-wip/app'


def edit(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f'Expected one target for {old!r}')
    return s.replace(old, new, 1)


def handoff(s):
    s = edit(s, 'from hero_layout import HOME_HERO_RECT\n',
             'from hero_layout import HOME_HERO_RECT\n'
             'from waiting_art import PHASES, STATUS_X, STATUS_Y, STATUS_W, STATUS_H, STATUS_BYTES\n')
    a = s.index('STATUS_X, STATUS_Y =')
    s = s[:a] + s[s.index('BOOT_VIEW =', a):]
    a = s.index('class BootReveal:')
    s = s[:a] + '''def native_image(lv, root, pixels, x, y, width, height):
    desc = lv.ffi.new('lv_image_dsc_t *')
    header = desc.header
    header.magic = 0x19
    header.cf = lv.COLOR_FORMAT.XRGB8888.value
    header.w, header.h, header.stride = width, height, width * 4
    desc.data_size = width * height * 4
    desc.data = pixels
    image = lv.image(root)
    image.set_pos(x, y)
    image._boot_source = desc, pixels
    lv._lvgl.lv_image_set_src(image._pointer, desc)
    image.remove_flag(lv.OBJ_FLAG.CLICKABLE | lv.OBJ_FLAG.SCROLLABLE)
    return image


def wait_status(assets, phase):
    try:
        with (Path(assets) / 'waiting.lvraw').open('rb') as source:
            source.seek(PHASES.index(phase) * STATUS_BYTES)
            pixels = source.read(STATUS_BYTES)
        return pixels if len(pixels) == STATUS_BYTES else None
    except OSError:
        return None


def wait_hero(assets, lv, index, digest=None):
    import hashlib

    _, _, width, height = HOME_HERO_RECT
    stride = width * 4
    size = stride * height
    try:
        with (Path(assets) / 'hero.raw').open('rb') as source:
            source.seek(index * size)
            scanout = source.read(size)
    except OSError:
        return None
    if len(scanout) != size:
        return None
    pixels = lv.ffi.new('uint8_t[]', size)
    lv._lvgl.lv_draw_sw_rotate(
        lv.ffi.from_buffer('const uint8_t[]', scanout), pixels,
        width, height, stride, stride, lv.DISPLAY_ROTATION._180.value,
        lv.COLOR_FORMAT.XRGB8888.value)
    if digest is None or hashlib.sha256(lv.ffi.buffer(pixels)).hexdigest() == digest:
        return pixels
    return None


''' + s[a:]
    s = s.replace('        self.bridge_pixels = self.bridge_desc = None\n', '', 1)
    s = s.replace('                self.bridge_pixels = self.bridge_desc = None\n', '')
    a = s.index('    def _descriptor(')
    b = s.index('    def _delete(', a)
    s = s[:a] + '''    def use_wait_status(self, pixels):
        if self.desc is not None and pixels is not None:
            self.buffer = self.lv.ffi.new('uint8_t[]', pixels)
            self.desc = True

''' + s[b:]
    s = edit(s, '                self.desc = self._descriptor(self.buffer, STATUS_W, STATUS_H)',
             '                self.desc = True')
    a = s.index('            import hashlib', s.index('    def bridge('))
    b = s.index('            def status_deleted', a)
    s = s[:a] + '''            lv = self.lv
            frame = self.frame
            pixels = wait_hero(self.assets, lv, frame.index, frame.digest)
            if pixels is None:
                return False
            self.bridge_image = native_image(lv, root, pixels, *HOME_HERO_RECT)
            self.bridge_status = native_image(lv, root, self.buffer, STATUS_X, STATUS_Y, STATUS_W, STATUS_H)

            def image_deleted(_event):
                self.bridge_image = None

''' + s[b:]
    s = edit(s, '        status = self._image(root, self.desc, self.buffer, STATUS_X, STATUS_Y)',
             '        status = native_image(lv, root, self.buffer, STATUS_X, STATUS_Y, STATUS_W, STATUS_H)')
    return s.replace('self.desc = self.buffer = None', 'self.buffer = None').replace(
        'self.desc is not None', 'self.buffer is not None').replace('self.desc is None', 'self.buffer is None').replace(
        '                self.desc = True\n', '').replace('            self.desc = True\n', '')


WAIT_VIEW = '''    def scr_offline(self):
        chrome = box(self.scr, 0, 0, W, TOP_Y + TOP_H)
        self.topbar(FX, offline=True, parent=chrome, overline='OFFLINE')
        view = self.current
        body = Region(self.scr, STATUS_X, STATUS_Y, STATUS_W, STATUS_H)
        ip = text(self.scr, '', STATUS_X + 16, 284, 'caption', TX3, width=STATUS_W - 32)
        actions = Region(self.scr, STATUS_X, 312, STATUS_W, 152)

        def draw_body(parent, phase, was):
            view.waiting_status = wait_status(os.path.join(HERE, 'boot-assets'), phase)
            if view.waiting_status is not None:
                pixels = lv.ffi.new('uint8_t[]', view.waiting_status)
                native_image(lv, parent, pixels, 0, 0, STATUS_W, STATUS_H)
            else:
                icon(parent, 'offline' if phase == 'printer_offline' else 'restart', 16, 24, 24, TX3)
                text(parent, WAIT_COPY[phase][0], TITLE_X, baseline(TITLE_BASELINE, 'title'), 'title', TX,
                     width=STATUS_W - TITLE_X - 16)
            if was and phase != 'starting':
                text(parent, 'A print was running.\\nIt may still be running.', TITLE_X,
                     baseline(BODY_BASELINE, 'body'), 'body', TX2,
                     width=STATUS_W - TITLE_X - 16, lines=2)
            if self.boot_reveal is not None and self.view == VIEWS['offline']:
                self.boot_reveal.use_wait_status(view.waiting_status)

        def refresh():
            long = self.offline_long()
            phase = 'printer_offline' if long else 'starting' if self.booting() else 'loading'
            was = (self.moon.last_online.get('print_stats') or {}).get('state') in ACTIVE
            (chrome.remove_flag if long else chrome.add_flag)(lv.OBJ_FLAG.HIDDEN)
            changed = body.update((phase, was), draw_body, phase, was)
            address = self.moon.net.get('ip')
            self.setx('offline_ip', ip, 'Printer address  %s' % address if long and address else '')
            return actions.update((long, long and was), self.offline_actions, long, was) or changed

        self.current.parts.append(refresh)

    def mount_waiting_hero(self, screen, reveal):
        frame = reveal.frame if reveal is not None and reveal.buffer is not None else None
        previous = self.screens.get(self.view)
        hero = getattr(previous, 'hero3d', None)
        index = frame.index if frame is not None else (hero.frame if hero is not None else 0)
        assets = os.path.join(HERE, 'boot-assets')
        pixels = wait_hero(assets, lv, index, frame.digest if frame is not None else None)
        if pixels is not None:
            native_image(lv, screen.root, pixels, *HOME_HERO_RECT).move_background()
        elif self.hero is not None:
            image_from_dsc(screen.root, *HOME_HERO_RECT[:2], self.hero[0]).move_background()

    def offline_actions(self, parent, show, was):
        if show:
            half = (STATUS_W - G) // 2
            button(parent, 0, 0, half, ACT_H, 'Restart screen', cb=lambda: self.hard_exit(3))
            button(parent, half + G, 0, half, ACT_H, 'Stock screen', sub='Hold · restarts', on_hold=lambda: self.to_stock(force=True))
            button(parent, 0, ACT_H + G, STATUS_W, ACT_H, 'Reboot', 'dng', 'power',
                   sub='Hold · ends print' if was else 'Hold 1 s', on_hold=lambda: self.reboot(force=True))

'''


def main_ui(s):
    anchor = next(line for line in s.splitlines(keepends=True) if line.startswith('from boot_handoff import '))
    s = edit(s, anchor, anchor + 'from boot_handoff import native_image, wait_hero, wait_status\n'
             'from hero_layout import HOME_HERO_RECT\n'
             'from waiting_art import BODY_BASELINE, COPY as WAIT_COPY, STATUS_X, STATUS_Y, STATUS_W, STATUS_H\n'
             'from waiting_art import TITLE_BASELINE, TITLE_X\n')
    s = edit(s, '''        elif reveal is not None:
            if screen.key == BROWSE_VIEWS['home']:''', '''        elif screen.key == VIEWS['offline'] and hasattr(screen, 'waiting_status'):
            if reveal is not None and reveal.fade_root is not None:
                reveal.cancel()
            self.mount_waiting_hero(screen, reveal)
            if reveal is not None:
                reveal.use_wait_status(screen.waiting_status)
            screen.root.update_layout()
        elif reveal is not None:
            if screen.key == BROWSE_VIEWS['home']:''')
    s = edit(s, '        rx, rw = 424, W - M - 424\n', '        rx, rw = STATUS_X, STATUS_W\n')
    s = s.replace('reveal.desc is not None', 'reveal.buffer is not None')
    a = s.index('    def scr_offline(')
    b = s.index('    def scr_error(', a)
    return s[:a] + WAIT_VIEW + s[b:]


def main():
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    transforms = {'waiting_art.py': lambda _: (HERE / 'waiting_art.py').read_text(),
                  'boot_handoff.py': handoff, 'main.py': main_ui}
    parts = []
    for name, fix in transforms.items():
        path = base / name
        old = path.read_text() if path.exists() else ''
        new = fix(old)
        parts.extend(unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                                  f'a/{name}' if old else '/dev/null', f'b/{name}', n=2))
        if old:
            print(name, sha256(path.read_bytes()).hexdigest())
    (HERE / 'PATCH-R5-WAITING.diff').write_text(''.join(parts))


if __name__ == '__main__':
    main()
