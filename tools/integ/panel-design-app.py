"""Expose capture-state checks while running the prepared integrated app normally."""

import json
import os
from pathlib import Path
import signal
import time

import main
import lvgl as lv
import moon
import r4_fixture as design


ROOT = Path(os.environ['KOBRA_CAPTURE_DIR'])
SETTINGS = main.App.scr_settings
design.R5_REQUIRED.update({
    '26': ('Home the printer first', 'Tap Home all, then try the move again.'),
    '41': ('PAUSED', 'You paused the print.'),
    '50': ('SCREEN ERROR', 'The screen app restarted after an error',
           'The printer is fine and any print continues.'),
})

UX1 = hasattr(moon, 'paused_runout')
if UX1:
    design.R5_REQUIRED.update({
        '11': ('Which slot feeds', 'White PETG', 'Material differs', 'Close'),
        '27': ('Wi-Fi', 'Lab', '192.0.2.147', 'Strong', 'Storage', 'Dims after 3 min', 'Stock screen'),
        '29': ('HEATING', 'Heating bed', '41\u00b0 \u2192 60\u00b0', 'FILAMENT'),
        '41': ('PAUSED', 'Paused by you'),
    })


def visible_labels(root):
    if not root.has_flag(lv.OBJ_FLAG.HIDDEN):
        if isinstance(root, lv.label):
            yield root.get_text()
        for index in range(root.get_child_count()):
            yield from visible_labels(root.get_child(index))


class DesignMoon(moon.Moon):
    def _read_net(self):
        net = {'ssid': 'Lab', 'ip': '192.0.2.147', 'signal': -51}
        if self.net != net:
            self.net = net
            self.notify()

    def meta(self, path):
        if design.config().get('loading'):
            return None
        return super().meta(path)


class DesignApp(main.App):
    def backlight(self, value):
        (ROOT / 'brightness').write_text(str(value))

    def scr_settings(self):
        if design.config().get('fallback'):
            raise RuntimeError('Deliberate design capture fallback')
        SETTINGS(self)

    def startup_frame(self, event):
        initial = not self.first_frame_rendered
        super().startup_frame(event)
        if os.environ.get('KOBRA_ADAPTIVE_PANEL') and initial and self.first_frame_rendered:
            with (ROOT / 'supervised-visible.jsonl').open('a') as log:
                print(json.dumps(dict(pid=os.getpid(), view=self.view, frame=time.monotonic(),
                                      boot_phase=os.environ.get('KOBRA_BOOT_STAGE'))), file=log)
        if os.environ.get('KOBRA_TIMED_PANEL') or not self.first_frame_rendered or self.display_pipeline is None:
            return
        if initial:
            self.save_scanout('boot-handoff')
        if self.view == main.BROWSE_VIEWS['home']:
            self.save_scanout('boot-first-home')

    def save_scanout(self, name):
        target = ROOT / (name + '.bgra')
        if target.is_file() or self.display_pipeline.scanout is None:
            return
        from panel_l8 import ActiveDrm, close_drm

        reader = ActiveDrm()
        try:
            target.write_bytes(reader._map(reader.current())[:])
        finally:
            close_drm(reader)

    def tick(self):
        state = design.config()
        previous = getattr(self, 'capture_state', {})
        if state != previous:
            self.capture_state = state
            if 'lamp' in state and state['lamp'] != previous.get('lamp'):
                self.moon._set_light(bool(state['lamp']))
            if state.get('files') != previous.get('files'):
                self.moon.refresh_files_on_open()
            if state.get('loading') != previous.get('loading'):
                self.moon.meta_ver += 1
            if elapsed := state.get('offline_elapsed'):
                if self.moon.offline_since is not None:
                    self.moon.offline_since = time.monotonic() - elapsed
            if state.get('busy'):
                self.moon.busy['filament'] = 'Loading slot 2'
                if elapsed := state.get('feeding_elapsed'):
                    self.load_progress = self.load_progress[0], time.monotonic() - elapsed
            else:
                self.moon.busy.pop('filament', None)
            if state.get('notice'):
                self.moon.notice = (state['notice'], bool(state.get('notice_error')), time.monotonic())
            if state.get('fallback') and not previous.get('fallback'):
                settings = main.BROWSE_VIEWS['settings']
                cached = self.screens.get(settings)
                if cached is not None and cached is not self.current:
                    self.screens.pop(settings)
                    main.delete_widgets(cached.root)
            if state.get('dim'):
                self.dim()
        super().tick()
        if getattr(self, 'lean_audit', False):
            self.audit_lean()

    def refresh_labels(self):
        result = super().refresh_labels()
        mode = getattr(self, 'printmode', None)
        if getattr(self, 'lean_audit', False) and mode is not None and mode.lean and self.view == main.VIEWS['print']:
            self.audit_label_times.append(time.monotonic_ns())
        return result

    def audit_lean(self):
        request = ROOT / 'lean-request'
        if not request.is_file():
            return
        mode = self.printmode
        hero = getattr(self.screens.get(main.BROWSE_VIEWS['home']), 'hero3d', None)
        snapshots = self.snapshots
        budget = getattr(self, 'memory_budget', None)
        state = dict(ns=time.monotonic_ns(), lean=mode.lean, speculative=mode.speculative, shed_pending=bool(mode.shed_pending),
                     memory_level=budget.level if budget is not None else None,
                     memory_sample=budget.previous if budget is not None else None,
                     growth_pending=getattr(self, 'growth_pending', None),
                     preview_bytes=main._thumb_cache.bytes,
                     view=self.view, files_page=self.files_page,
                     capture_count=getattr(snapshots, 'captures', 0),
                     entries=len(snapshots.entries) if snapshots is not None else 0,
                     transition_count=self.audit_transition_count,
                     hero_frame=hero.frame if hero else None, hero_motion=bool(hero and hero.timer),
                     tint_running=bool(hero and hero.cache_worker and hero.cache_worker.poll() is None),
                     files_prefetch=self.files_thumbs.allow_read_ahead,
                     files_ready=len(self.files_thumbs.ready), labels=list(self.audit_label_times))
        pending = ROOT / 'lean-observed.next'
        pending.write_text(json.dumps(state))
        pending.replace(ROOT / 'lean-observed.json')
        request.unlink()

    def observe(self, _):
        self.sample_tint_memory()
        request = ROOT / 'frame.request'
        if not request.is_file():
            return
        name = request.read_text().strip()
        error = ''
        owned = []
        try:
            lv.refr_now(self.disp)
            pipeline = self.display_pipeline
            if pipeline is not None and pipeline.scanout is not None:
                pipeline.present(wait_all=True)
                scanout = pipeline.scanout
                owned = [page.fb_id for page, _ in scanout._pages]
                owned.extend(snapshot.page.fb_id for snapshot in getattr(scanout, '_snapshots', ()))
            if name.startswith('r5-'):
                error = self.verify_capture(name)
        except (AssertionError, AttributeError, RuntimeError) as failure:
            error = repr(failure)
        state = dict(name=name, error=error, view=self.view, ready=self.first_frame_rendered, owned=owned)
        try:
            pending = ROOT / 'frame.next'
            pending.write_text(json.dumps(state))
            pending.replace(ROOT / 'frame.observed')
        finally:
            request.unlink()

    def sample_tint_memory(self):
        home = self.screens.get(main.BROWSE_VIEWS['home'])
        hero = getattr(home, 'hero3d', None)
        worker = getattr(hero, 'cache_worker', None)
        if worker is None or worker.poll() is not None:
            return
        try:
            fields = Path(f'/proc/{worker.pid}/status').read_text().splitlines()
            rss = next(int(row.split()[1]) for row in fields if row.startswith('VmHWM:'))
        except (FileNotFoundError, ProcessLookupError, StopIteration):
            return
        self.tint_rss[worker.pid] = max(rss, self.tint_rss.get(worker.pid, 0))

    def verify_capture(self, name):
        # These r5 frames now render the same native status artwork as Bootscreen.
        state = name.split('-')[1]
        if name in ('r5-art-lamp-on', 'r5-art-lamp-off'):
            lamp_on = name.endswith('-on')
            hero = self.active_home_hero()
            if (hero is None or not hero.ok or hero.phase != 'idle' or hero.variant != lamp_on
                    or self.moon.light != lamp_on or not hero.shows_display_status
                    or hero.display_status[0] != 'ready'):
                return 'Expected settled Ready on the model display with the requested lamp state'
            return ''
        if name == 'r5-idle-home':
            return '' if self.view == main.BROWSE_VIEWS['home'] and not self.printing() else 'Expected idle Home'
        if state in ('02', '35', '54', '63', '65', '68', '71', 'home'):
            from hero3d import loaded_filament_color

            hero = self.active_home_hero()
            if hero is None or not hero.ok or hero.image is None:
                return 'Expected the retained printer-only Home hero'
            mode = getattr(self, 'printmode', None)
            gallery = name.startswith('r5-home-colour-') or name == 'r5-home-red-filament'
            if gallery and (mode is not None and mode.lean or hero.phase != 'idle'):
                return 'Expected a settled RICH Home for the filament colour palette'
            if mode is None or not mode.lean:
                expected = loaded_filament_color(self.st().get('mmu'), main.parse_hex)
                if gallery:
                    requested = 0xe53935 if name == 'r5-home-red-filament' else int(name.rsplit('-', 1)[1], 16)
                    if expected != requested:
                        return 'Palette fixture has not published the requested filament colour'
                if hero.color != expected:
                    return f'Expected Home filament colour {expected}, found {hero.color}'
            if gallery:
                return ''
        if state == '47':
            return '' if self.view == main.BOOT_VIEW or (self.view == main.VIEWS['offline'] and self.booting()) else 'Expected Startup'
        if state in ('48', '49'):
            if self.view != main.VIEWS['offline'] or self.offline_long() != (state == '49'):
                return 'Expected Offline'
            if getattr(self.current, 'waiting_status', None) is None:
                return 'Offline must render the native r5 waiting artwork'
            return ''
        if state == '20':
            return '' if self.view == main.BROWSE_VIEWS['filament'] and self.sel_slot == 3 and not self.gates()[3]['ok'] else 'Expected empty slot 4'
        if UX1 and state in ('54', '57'):
            labels = ' '.join(' '.join(visible_labels(self.scr)).split())
            if state == '57':
                if self.view != main.VIEWS['print'] or moon.paused_runout(self.st()) != (True, 1):
                    return 'Expected Print paused by slot 2 runout'
                required = ('PAUSED', 'Out of filament', 'Load a new spool on the Filament screen', 'Resume')
            else:
                required = ('Starting', 'Heating bed', '41\u00b0 \u2192 60\u00b0')
            missing = [label for label in required if label not in labels]
            return f'Missing {missing}: {labels}' if missing else ''
        return design.verify_frame(self, lv, name)


def build():
    main.Moon = DesignMoon
    app = DesignApp()
    app.tint_rss = {}
    if os.environ.get('KOBRA_TIMED_PANEL'):
        from collections import deque

        app.lean_audit = hasattr(app, 'printmode')
        app.audit_label_times = deque(maxlen=256)
        app.audit_transition_count = 0
        scanout = getattr(app.display_pipeline, 'scanout', None)
        if app.lean_audit and scanout is not None and hasattr(scanout, 'start_transition'):
            start_transition = scanout.start_transition

            def audited_transition(*args, **kwargs):
                if app.printmode.lean:
                    app.audit_transition_count += 1
                return start_transition(*args, **kwargs)

            scanout.start_transition = audited_transition
    else:
        app.capture_timer = lv.timer_create(app.observe, 40, None)
    return app


def run(app):
    from panel_tail_stages import install

    dump_tail = install(app)
    flush_rail = None
    if os.environ.get('KOBRA_RAIL_AUDIT') == '1':
        from panel_rail_audit import install as audit_rail

        trace_name = os.environ.get('KOBRA_RAIL_TRACE_NAME', 'production-transitions.jsonl')
        flush_rail = audit_rail(app, ROOT / trace_name,
                                live=os.environ.get('KOBRA_LIVE_RAIL_AUDIT') == '1',
                                cadence=os.environ.get('KOBRA_CADENCE_RAIL_AUDIT') == '1')
    (ROOT / 'app.ready').touch()
    try:
        app.run()
    finally:
        if flush_rail is not None:
            flush_rail()
        dump_tail(ROOT / 'files-stages.jsonl')
        (ROOT / 'tint-worker-rss.json').write_text(json.dumps(app.tint_rss))


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, main.stop_requested)
    Path(os.environ['KOBRA_APP_PID_PATH']).write_text(str(os.getpid()))
    run(build())
