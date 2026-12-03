"""Apply the small boot continuation seam to a copy of the design3d module."""
from pathlib import Path
import sys

path = Path(sys.argv[1])
s = path.read_text()
s = s.replace("import lvgl as lv", "import lvgl as lv\n\nfrom hero_layout import BOOT_FRAME_PERIOD, HOME_HERO_RECT", 1)
a = s.index('    def attach(self, parent, x, y):')
s = s[:a] + '''    def adopt_boot_frame(self, receipt):
        """Keep exactly the outgoing light-off frame and defer live tint until reveal."""
        if (not self.ok or not 0 <= receipt.index < self.assets.count
                or (self.assets.width, self.assets.height) != HOME_HERO_RECT[2:]):
            return False
        import hashlib
        bank = 1 - self.bank
        try:
            self._read_base(receipt.index, False, bank)
        except (OSError, ValueError, zlib.error):
            return False
        if hashlib.sha256(self.base[bank].view).hexdigest() != receipt.digest:
            return False
        self.suspend()
        self.bank, self.frame, self.variant = bank, receipt.index, False
        self.position = float(receipt.index)
        self.boot_frozen = True
        self.primed_rest = False
        self.intro_pending = None
        self.from_cache = False
        if self.image is not None:
            self._present(force=True)
        return True

    def release_boot_frame(self, resume=False):
        self.boot_frozen = False
        self.position = float(self.frame)
        self.return_due = time.monotonic() + RETURN_DELAY
        if resume and self.image is not None and self.can_animate():
            # Continue from the held angle and in the boot turntable's direction.
            self._animate('boot', self.position + 3, BOOT_FRAME_PERIOD)

    def attach_home(self, root):
        return self.attach(root, *HOME_HERO_RECT[:2])

''' + s[a:]
s = s.replace('        self.primed_rest = False\n        self.return_due', '        self.primed_rest = False\n        self.boot_frozen = False\n        self.return_due', 1)
s = s.replace('''        a = self.assets
        frame = round(self.position) % a.count''','''        if self.boot_frozen:
            self.base[self.bank].show(self.image)
            for child in self.overlays:
                if child is not None:
                    child.add_flag(lv.OBJ_FLAG.HIDDEN)
            return True
        a = self.assets
        frame = round(self.position) % a.count''',1)
s = s.replace('''    def update(self, color, allow_intro):
        if self.image is None or not self.ok:''', '''    def update(self, color, allow_intro):
        if self.image is None or not self.ok or self.boot_frozen:''', 1)
s = s.replace('''    def _touch_event(self, event):
        code = event.get_code()
        ev = lv.EVENT_CODE''', '''    def _touch_event(self, event):
        if self.boot_frozen:
            return
        code = event.get_code()
        ev = lv.EVENT_CODE''', 1)
s = s.replace("            if phase in ('flick', 'wake')", "            if phase == 'boot':\n                if t < 1.:\n                    return\n                self.position = start + 1\n                self.motion = None if self.position >= end else (\n                    'boot', self.position, end, time.monotonic(), duration)\n                prior = self.frame\n                if self._present() and prior != self.frame:\n                    lv.refr_now(self.display)\n                if self.motion is None:\n                    self.position %= self.assets.count\n                    self._stop_timer()\n                return\n            if phase in ('flick', 'wake')", 1)
path.write_text(s)
