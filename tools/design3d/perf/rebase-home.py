"""Rebase the Home hooks onto the current UI and verify Home → Filament composition."""
import ast
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


track = Path(__file__).resolve().parents[1]
ui = track.parent / 'design' / 'app'
base = track / 'rebase-base'
combined = track / 'integrated'
names = ('main.py', 'moon.py')


def change(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'UI source changed around {old.splitlines()[0]!r}')
    return source.replace(old, new, 1)


def patch_bytes(expected):
    parts = []
    for name in names:
        result = subprocess.run(['diff', '-u', '--label', f'a/{name}', '--label', f'b/{name}',
                                 str(base / name), str(expected / name)], capture_output=True)
        if result.returncode not in (0, 1):
            result.check_returncode()
        parts.append(result.stdout)
    return b''.join(parts)


for directory in (base, combined):
    directory.mkdir(exist_ok=True)
for name in names:
    shutil.copy2(ui / name, base / name)
    shutil.copy2(base / name, combined / name)
filament_patch = (track / 'filament_mock' / 'PATCH.diff').read_bytes()
patch_command = ['patch', '--batch', '--forward', '--fuzz=0', '--no-backup-if-mismatch', '-p1']
subprocess.run([*patch_command, '--dry-run'], cwd=combined, input=filament_patch, check=True)

main = (base / 'main.py').read_text(encoding='utf-8')
main = change(main, '\nW, H = 800, 480', '\nfrom hero3d import Hero3D, loaded_filament_color  # noqa: E402\n\nW, H = 800, 480')
start = main.index('def image_dsc_from_bin(')
end = main.index('def image_from_dsc(', start)
assert main.count('image_dsc_from_bin(') == 2
main = main[:start] + main[end:]
main = change(main, '''        self.hero = None
        try:   # design prototype: one static 3D-hero frame (the 3D lead owns the turntable)
            self.hero = image_dsc_from_bin(os.path.join(HERE, 'assets', 'hero.bin'))
        except Exception as e:
            log.info('no hero frame: %s', e)
''', '')
main = change(main, '''        self.moon = Moon()
        global THUMBS''', '''        self.moon = Moon()
        self.hero3d = Hero3D(HERE, self.disp, self.touch, lambda: self.moon.light,
                             self.hero_can_animate, self.guard, is_printing=self.printing)
        global THUMBS''')
main = change(main, '''    def gates_sig(self):''', '''    def hero_color(self):
        return loaded_filament_color(self.st().get('mmu'), parse_hex)

    def hero_can_animate(self):
        return not (self.dimmed or self.printing() or self.overlay is not None or self.error_context is not None)

    def gates_sig(self):''')
main = change(main, '''    def _down(self):
        if self.dimmed:''', '''    def _down(self):
        self.hero3d.interaction(True)
        if self.dimmed:''')
main = change(main, '''        self.last_touch = time.monotonic()

    def backlight''', '''        self.last_touch = time.monotonic()
        self.hero3d.interaction(False)

    def backlight''')
main = change(main, '''        self.dimmed = True

    def wake''', '''        self.dimmed = True
        self.hero3d.suspend()

    def wake''')
main = change(main, '''        self.last_touch = time.monotonic()

    # ---------------------------------------------------------------- navigation''', '''        self.last_touch = time.monotonic()
        self.hero3d.wake()

    # ---------------------------------------------------------------- navigation''')
main = change(main, '''            s = base + (self.gates_sig(), self.pstate())
            if name in ('home', 'files', 'start'):''', '''            s = base + (self.gates_sig(), self.pstate())
            if name == 'home':
                s += (self.hero3d.ok,)
            if name in ('home', 'files', 'start'):''')
main = change(main, '''        old = self.scr
        new = lv.obj(None)''', '''        old = self.scr
        if name != 'home':
            self.hero3d.suspend()
        self.hero3d.detach()
        new = lv.obj(None)''')
main = change(main, '''                os._exit(1)
            new.delete()''', '''                os._exit(1)
            self.hero3d.detach()
            new.delete()''')
main = change(main, '''        if old:
            old.delete()

    def scr_fallback''', '''        if old:
            old.delete()
        if self.hero3d.image is not None:
            self.hero3d.update(self.hero_color(), allow_intro=not (self.finger or self.guard()))
            self.hero3d.home_loaded(bool(self.st().get('online')))

    def scr_fallback''')
main = change(main, '''        finger = self.finger and now - self.last_touch < 8   # a lost RELEASED must not freeze the UI''',
              '''        self.hero3d.poll_tint(self.hero_color())
        finger = self.hero3d.tracking or (self.finger and now - self.last_touch < 8)''')
main = change(main, '''        self.moon.send('light', on=not self.moon.light, what='Light')
''', '''        self.moon.send('light', on=not self.moon.light, what='Light')
        self.hero3d.update(self.hero_color(), allow_intro=False)
''')
main = change(main, '''        """Home: 3D hero left (304x404 at 112,64, pure black, no frame), right column 424..784:
        last-print card (160), the one primary action (72), slot chips 2x2 (68 + 8 + 68)."""''',
              '''        """Home with the printer turntable, print card, primary action and slot chips."""''')
main = change(main, '''        if self.hero is not None:
            image_from_dsc(self.scr, 112, 64, self.hero[0])   # = hero3d's 320x428 frame at (104, 52)
        rx, rw = 424, W - M - 424''', '''        self.hero3d.set_color(self.hero_color())
        attached = self.hero3d.attach(self.scr, RAIL_W, 52)

        def update_hero():
            finger = self.hero3d.tracking or (self.finger and time.monotonic() - self.last_touch < 8)
            self.hero3d.update(self.hero_color(), allow_intro=not (finger or self.guard()))

        self.upd.append(update_hero)
        rx = RAIL_W + self.hero3d.assets.width if attached else X0
        rw = W - M - rx''')
main = change(main, '''            nxt = lv.timer_handler()
            try:
                wait = min(0.05, max(0.01, int(nxt) / 1000.0))''',
              '''            nxt = lv.timer_handler()
            if self.hero3d.waiting_intro:
                self.hero3d.after_refresh(time.monotonic() - now, not (self.finger or self.guard()))
            try:
                floor = 0.001 if self.hero3d.phase != 'idle' else 0.01
                wait = min(0.05, max(floor, int(nxt) / 1000.0))''')

moon = (base / 'moon.py').read_text(encoding='utf-8')
if "'gate', 'filament', 'num_gates'" not in moon:
    moon = change(moon, "'gate', 'num_gates'", "'gate', 'filament', 'num_gates'")
for name, code in zip(names, (main, moon)):
    ast.parse(code, filename=name)
    (track / name).write_text(code, encoding='utf-8')
home_patch = patch_bytes(track)
subprocess.run(patch_command, cwd=combined, input=home_patch, check=True)
for name in names:
    assert (combined / name).read_bytes() == (track / name).read_bytes()
subprocess.run(patch_command, cwd=combined, input=filament_patch, check=True)
ace_widget = track / 'proto_fil' / 'ace_widget.py'
shutil.copy2(ace_widget, combined / ace_widget.name)
for name in names:
    ast.parse((combined / name).read_bytes(), filename=name)
integration_patch = patch_bytes(combined)
for name in names:
    assert (base / name).read_bytes() == (ui / name).read_bytes(), f'{name} changed during rebase'

(track / 'PATCH.diff').write_bytes(home_patch)
(track / 'INTEGRATE.diff').write_bytes(integration_patch)
metadata = {}
for name in names:
    path = base / name
    metadata[name] = dict(mtime=datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(),
                          sha256=hashlib.sha256(path.read_bytes()).hexdigest())
metadata['filament_patch_sha256'] = hashlib.sha256(filament_patch).hexdigest()
metadata['ace_widget_sha256'] = hashlib.sha256((combined / ace_widget.name).read_bytes()).hexdigest()
(base / 'revision.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
print(f"Rebased main.py mtime {metadata['main.py']['mtime']}")
