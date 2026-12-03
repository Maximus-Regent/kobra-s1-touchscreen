"""Apply Printmode to a private copy of the final integration app."""
from pathlib import Path
import shutil
import sys


base, dest = map(Path, sys.argv[1:])
shutil.copytree(base, dest, symlinks=True)
shutil.copyfile(Path(__file__).with_name('printmode.py'), dest / 'printmode.py')


def edit(name, edits):
    path = dest / name
    code = path.read_text()
    for before, after in edits:
        if code.count(before) != 1:
            raise ValueError(f'{name}: expected one match for {before!r}, got {code.count(before)}')
        code = code.replace(before, after)
    path.write_text(code)


edit('ui_priority.py', [
    ('''        if not self.enabled or self.foreground is None:
            return
        mode = activity_mode(status, locally_active)
''', '''        self.set_mode(activity_mode(status, locally_active))

    def set_mode(self, mode):
        if not self.enabled or self.foreground is None:
            return
'''),
])

edit('moon.py', [
    ('''        self.offline_since = None  # monotonic time the connection first failed (None = online)
''', '''        self.offline_since = None  # monotonic time the connection first failed (None = online)
        self.memory_event_at = 0.0  # Written by the status subscription thread.
'''),
    ('''                self._fails = 0
                self.offline_since = None
''', '''                if self._fails:
                    self._request_memory_shed()
                self._fails = 0
                self.offline_since = None
'''),
    ('''            elif method == 'notify_klippy_disconnected':
                raise MoonError('Printer firmware disconnected')
            elif method == 'notify_klippy_ready':
                objects, pending = None, None  # Klippy discarded the old subscription.
''', '''            elif method == 'notify_klippy_disconnected':
                self._request_memory_shed()
                raise MoonError('Printer firmware disconnected')
            elif method == 'notify_klippy_ready':
                self._request_memory_shed()
                objects, pending = None, None  # Klippy discarded the old subscription.
'''),
    ('''            elif params and isinstance(params[0], dict):
''', '''            elif method == 'notify_filelist_changed':
                self._request_memory_shed()
                if params and isinstance(params[0], dict) and any(
                        (params[0].get(key) or {}).get('root') == 'gcodes' for key in ('item', 'source_item')):
                    self._schedule_file_change(params[0])
            elif params and isinstance(params[0], dict):
'''),
    ('''                elif method == 'notify_filelist_changed' and any(
                        (notice.get(key) or {}).get('root') == 'gcodes' for key in ('item', 'source_item')):
                    self._schedule_file_change(notice)
''', ''),
    ('''    def _publish_state(self, state):
''', '''    def _request_memory_shed(self):
        self.memory_event_at = time.monotonic()
        self.notify()

    def _publish_state(self, state):
'''),
])

edit('main.py', [
    ('from ui_priority import Foreground, UiPriority',
     'from ui_priority import Foreground, UiPriority, activity_mode\nfrom printmode import PrintMode'),
    ('        self.ui_priority = UiPriority()\n',
     '        self.ui_priority = UiPriority()\n        self.printmode = PrintMode()\n'),
    ('        self.files_thumbs = _thumb_cache.files\n',
     '        self.files_thumbs = _thumb_cache.files\n'
     '        self.files_cache_lean = self.printmode.lean_requested()\n'
     '        self.files_thumbs.set_lean(self.files_cache_lean)\n'),
    ('''        if (hero := self.active_home_hero()) is not None:
            hero.interaction(True)
''', '''        if not self.printmode.lean and (hero := self.active_home_hero()) is not None:
            hero.interaction(True)
'''),
    ('''        if (hero := self.active_home_hero()) is not None:
            hero.interaction(False)
''', '''        if not self.printmode.lean and (hero := self.active_home_hero()) is not None:
            hero.interaction(False)
'''),
    ('''        kind, delta, travel = contact.release(us)
''', '''        animate = self.printmode.speculative
        kind, delta, travel = contact.release(us, coast=animate)
'''),
    ('''        if offset:
            MOTION.start(surface, lambda t: self.shift_files(view, round(offset * (1 - t))), spec)
''', '''        if not animate:
            if self.shift_files(view, 0):
                MOTION.request_frame()
        elif offset:
            MOTION.start(surface, lambda t: self.shift_files(view, round(offset * (1 - t))), spec)
'''),
    ('''            if screen.key == BROWSE_VIEWS['home']:
                hero = getattr(screen, 'hero3d', None) or getattr(self, 'hero3d', None)
                reveal.reveal''', '''            if screen.key == BROWSE_VIEWS['home'] and self.printmode.speculative:
                hero = getattr(screen, 'hero3d', None) or getattr(self, 'hero3d', None)
                reveal.reveal'''),
    ('''        if (not self.first_frame_rendered or self.touching() or MOTION.tracks or self.toast_obj is not None
''', '''        if (self.printmode.lean_requested(now) or self.memory_pressure or not self.first_frame_rendered
                or self.touching() or MOTION.tracks or self.toast_obj is not None
'''),
    ('''        if (not self.snapshots_enabled or self.boot_player_pending or not self.first_frame_rendered
''', '''        if (self.printmode.lean_requested(now) or not self.snapshots_enabled
                or self.boot_player_pending or not self.first_frame_rendered
'''),
    ('''            self.snapshots.active = self.current
        return self.snapshots.capture_one''', '''            self.snapshots.active = self.current
            self.snapshots.allow_effect = lambda: self.printmode.speculative
        return self.snapshots.capture_one'''),
    ('''            if (self.snapshots is not None and screen.key in BROWSE_TABS and
                    self.pstate() in ('standby', 'complete')):
''', '''            if self.snapshots is not None and screen.key in BROWSE_TABS:
'''),
    ('''                if (not self.dimmed and self.current is self.screens.get(self.view) and self.frame_pending is None
''', '''                if (not self.printmode.lean_requested(now) and not self.memory_pressure and not self.dimmed
                        and self.current is self.screens.get(self.view) and self.frame_pending is None
'''),
    ('''            if now < idle_at:
                deadline = min(deadline, idle_at)
''', '''            if not self.printmode.lean_requested(now) and now < idle_at:
                deadline = min(deadline, idle_at)
'''),
    ('''        return deadline

    def update_priority(''', '''        return min(deadline, self.printmode.deadline(now, busy=finger or modal or self.dimmed))

    def update_priority('''),
    ('''        self.ui_priority.state(self.st(), locally_active=locally_active)

    def update_screen''', '''        activity = activity_mode(self.st(), locally_active)
        mode = self.printmode
        mode.observe(activity, now, memory_event_at=self.moon.memory_event_at)
        if activity != 'idle':
            self.ui_priority.set_mode(activity)
        home = self.screens.get(BROWSE_VIEWS['home'])
        hero = getattr(home, 'hero3d', None)
        if hero is not None and (mode.lean_requested(now) or self.memory_pressure):
            hero.stop_tint()
        if mode.lean_requested(now):
            self.set_files_cache_lean(True)
        self.service_printmode(now, hero)
        if not mode.lean_requested(now):
            self.set_files_cache_lean(False)
        if activity == 'idle':
            self.ui_priority.set_mode('active' if mode.lean else 'idle')

    def set_files_cache_lean(self, lean):
        if self.files_cache_lean != lean:
            self.files_cache_lean = lean
            self.files_thumbs.set_lean(lean)
            self.moon.prefetch_file_metadata(())
            if self.view == BROWSE_VIEWS['files']:
                self.request_files_window(shown=True)

    def service_printmode(self, now, hero):
        mode = self.printmode
        target = mode.target(now)
        if target == mode.lean and not mode.shed_pending:
            return
        if (self.touching() or MOTION.tracks or self.idle_input_pending() or
                (self.snapshots is not None and self.snapshots.transition is not None)):
            return
        if target != mode.lean:
            mode.switch(target)
            if hero is not None:
                if target:
                    hero.suspend()
                else:
                    hero.resume()
        if not mode.shed_pending:
            return
        pipeline = self.display_pipeline
        scanout = pipeline.scanout if pipeline is not None else None
        if self.modal_open() or (scanout is not None and scanout.busy):
            return
        if self.snapshots is not None and not self.snapshots.shed_snapshots():
            return
        _thumb_cache.shed_unpinned()
        self.heap_trim.request(after_shed=True)
        mode.shed_pending = False

    def update_screen'''),
    ('''        if self.attn is None or self.attn[0] != want[0] or self.attn[1] != state:
''', '''        attention_changed = self.attn != (want[0], state)
        if attention_changed:
'''),
    ('''        switching = not finger and (want != self.view or (not self.modal_open() and (retry or self.render_pending)))
''', '''        finishing_effect = (self.snapshots is not None and self.snapshots.transition is not None
                            and self.printmode.target(now) != self.printmode.lean)
        switching = (not finger and not finishing_effect
                     and (want != self.view or (not self.modal_open() and (retry or self.render_pending))))
'''),
    ('''            elif not self.dimmed:
                # The offline timeout''', '''            elif not self.dimmed and self.printmode.allow_live(
                    now, immediate=attention_changed or pk != self.last_live_pending):
                self.last_live_pending = pk
                # The offline timeout'''),
    ('        self.frame_pending = None\n', '        self.frame_pending = self.last_live_pending = None\n'),
    ('''                if HOTPATH_TUNING:
                    self.collect_idle_garbage(now)
''', '''                if HOTPATH_TUNING and self.printmode.speculative:
                    self.collect_idle_garbage(now)
'''),
    ('''                capture = self.snapshots_enabled and want in BROWSE_TABS and state in ('standby', 'complete')
''', '''                capture = self.snapshots_enabled and want in BROWSE_TABS
'''),
    ('''            if want[0] == 'browse' and state not in ACTIVE:
                self.request_files_window(shown=False)
            elif state in ACTIVE:
''', '''            if not self.printmode.lean_requested(now) and want[0] == 'browse':
                self.request_files_window(shown=False)
            elif self.printmode.lean_requested(now):
'''),
    ('''        def can_animate():
            active = lv.screen_active()
            return (active is not None and active._pointer == view.root._pointer
                    and not self.modal_open() and not self.dimmed and not self._wake_pending
                    and not self.printing()
                    and (self.snapshots is None or self.snapshots.transition is None))

        hero = Hero3D(HERE, self.disp, self.touch, lambda: self.moon.light, can_animate,
                      self.guard, is_printing=self.printing,
''', '''        def can_animate():
            active = lv.screen_active()
            return (not self.printmode.lean and active is not None and active._pointer == view.root._pointer
                    and not self.modal_open() and not self.dimmed and not self._wake_pending
                    and (self.snapshots is None or self.snapshots.transition is None))

        hero = Hero3D(HERE, self.disp, self.touch, lambda: self.moon.light, can_animate,
                      self.guard, is_printing=self.printmode.lean_requested,
                      lean=lambda: self.printmode.lean,
'''),
    ('''        view.upd.append(lambda: hero.update(colour(), allow_intro=not self.touching()))
''', '''        next_tint = 0.0

        def update_hero():
            nonlocal next_tint
            safe = self.printmode.speculative and not self.touching() and not self.memory_pressure
            now = time.monotonic()
            color = colour() if not self.printmode.lean else None
            if safe and not self.printmode.lean_requested(now) and can_animate() and now >= next_tint:
                next_tint = now + 1
                if hero.cache_worker is not None or (not _thumb_cache.decode_active()
                                                     and available_kib() >= 74 * 1024):
                    hero.poll_tint(color)
            hero.update(color, allow_intro=safe)

        view.upd.append(update_hero)
'''),
    ('''        if shown and self.pstate() not in ACTIVE:
''', '''        cache_lean = self.printmode.lean_requested()
        read_ahead = not cache_lean and self.files_thumbs.allow_read_ahead
        if read_ahead:
'''),
    ('''        self.moon.prefetch_file_metadata(wanted if self.files_thumbs.allow_read_ahead else current)
''', '''        self.moon.prefetch_file_metadata(wanted if shown or read_ahead else ())
'''),
    ('''        self.files_thumbs.request({key: (m.get('thumb') or m.get('thumb_small')) if m else None
                                   for key, m in rows.items()}, len(current) if shown else 0)
''', '''        sources = {key: (m.get('thumb') or m.get('thumb_small')) if m else None for key, m in rows.items()}
        self.files_thumbs.request(sources if shown or not cache_lean else {}, len(current) if shown else 0)
'''),
])

edit('thumb_cache.py', [
    ('''            if not visible:
                break
''', '''            if not visible and not self.allow_read_ahead:
                break
'''),
    ('''        monitor = self._window[0] or self._disk
''', '''        monitor = self._window[0] or (not self._lean and self._disk)
'''),
])

edit('touch_gesture.py', [
    ('''    def release(self, us):
''', '''    def release(self, us, *, coast=True):
'''),
    ('''        vx, vy = self.velocity(us)
        delta = 1 if dx < 0 else -1
''', '''        delta = 1 if dx < 0 else -1
        if not coast:
            return 'drag', delta if abs(dx) >= PAGE_SWIPE else 0, 0.0
        vx, vy = self.velocity(us)
'''),
])

edit('heap_trim.py', [
    ('''        self.trim = None
''', '''        self.trim = None
        self.shed_requested = False
'''),
    ('''    def request(self):
        if self.timer is not None:
            self.timer.reset()
''', '''    def request(self, *, after_shed=False):
        if self.timer is not None:
            self.shed_requested |= after_shed
            self.timer.reset()
'''),
    ('''        if now - self.last_trim < 30:
            return
        self.last_trim = now
''', '''        if not self.shed_requested and now - self.last_trim < 30:
            return
        self.shed_requested = False
        self.last_trim = now
'''),
])

edit('instant_nav.py', [
    ('''        self.can_prime = can_prime
''', '''        self.can_prime = can_prime
        self.allow_effect = lambda: True
'''),
    ('''            if self.neon is not None:
                if not self.start_neon''', '''            if not self.allow_effect():
                if not backend.present_snapshot(entry.page):
                    return False
            elif self.neon is not None:
                if not self.start_neon'''),
])

edit('hero3d.py', [
    ('''                 *, widget_event, delete_widgets):''',
     '''                 *, widget_event, delete_widgets, lean=lambda: False):'''),
    ('''        self.can_animate = can_animate
''', '''        self.can_animate = can_animate
        self.lean = lean
'''),
    ('''        mode = os.environ.get('KOBRA_HERO_INTRO')
''', '''        mode = os.environ.get('KOBRA_HERO_INTRO', 'spin')
'''),
    ('''def _advise_intro(files, cache_dir):''',
     '''def _advise_intro(files, cache_dir, active):'''),
    ('''    for path in files:
        try:
            with open(path, 'rb', buffering=0) as handle:''',
     '''    for path in files:
        if active():
            return
        try:
            with open(path, 'rb', buffering=0) as handle:'''),
    ('''        threading.Thread(target=_advise_intro, args=(files, cache_dir), daemon=True).start()
''', '''        threading.Thread(target=_advise_intro, args=(files, cache_dir, self.is_printing), daemon=True).start()
'''),
    ('''    def poll_tint(self, color):
''', '''    def stop_tint(self):
        if self.cache_worker is not None and self.cache_worker.poll() is not None:
            self.cache_worker = None
        self._stop_worker()

    def poll_tint(self, color):
'''),
    ('''        """Poll the one background worker from the app's existing update timer."""
''', '''        """Poll the one background worker from the app's existing update timer."""
        if self.is_printing():
            self.stop_tint()
            return
'''),
    ('''        if self.intro_pending == 'intro' and self.intro_deadline is None:
            self.intro_deadline = time.monotonic() + INTRO_WAIT
            self._prefetch_intro()
        return True

    def _prefetch_intro''', '''        if not self.lean():
            self.resume()
        return True

    def resume(self):
        if self.intro_pending == 'intro' and self.intro_deadline is None:
            self.intro_deadline = time.monotonic() + INTRO_WAIT
            self._prefetch_intro()

    def _prefetch_intro'''),
    ('''        if self.image is None or not self.ok or self.boot_frozen:
            return False
        before = self.frame''', '''        if self.image is None or not self.ok or self.boot_frozen or self.lean():
            return False
        before = self.frame'''),
    ('''                and self.motion is None and not self.pressed and self.frame):
            return self.return_due
''', '''                and self.motion is None and not self.pressed):
            if self.waiting_intro:
                return self.intro_deadline
            if self.frame:
                return self.return_due
'''),
    ('''            elif allow_intro and (due := self.wake_deadline()) is not None and time.monotonic() >= due:
                count = self.assets.count
''', '''            elif allow_intro and (due := self.wake_deadline()) is not None and time.monotonic() >= due:
                if self.waiting_intro:
                    self.after_refresh(0, allow_intro=True)
                    return True
                count = self.assets.count
'''),
])
