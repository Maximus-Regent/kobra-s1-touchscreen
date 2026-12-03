"""Driver fixture inserted into FX60's existing host DRM and replay harness."""


def pressure_route(panel):
    arm = os.environ['budget']

    def until(predicate):
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            if result := predicate():
                return result
            time.sleep(.02)
        raise AssertionError('Pressure route timed out')

    app = until(lambda: pressure_app['app'])

    def page_count():
        snapshots = app.snapshots
        return len(snapshots.entries) if snapshots is not None else 0

    def all_captured():
        entries = tuple(app.snapshots.entries.values()) if app.snapshots is not None else ()
        return len(entries) == 5 and all(entry.screen is not None for entry in entries)

    def rss(phase, since=None):
        memory = Path('/proc/self/smaps_rollup').read_text()
        kib = next(int(line.split()[1]) for line in memory.splitlines() if line.startswith('Rss:'))
        elapsed = None if since is None else round(1000 * (time.monotonic() - since), 1)
        print(json.dumps(dict(arm=arm, phase=phase, rss_kib=kib, rail_pages=page_count(), elapsed_ms=elapsed)),
              flush=True)

    until(lambda: all_captured() and not app.snapshots.backend.busy)
    rss('warm')
    onset = time.monotonic()
    pressure_app['kib'] = 65 * 1024
    if arm == 'candidate':
        until(lambda: page_count() == 1)
    else:
        time.sleep(2)
        assert page_count() == 5
    rss('pressure', onset)
    with fixtures.open('wb', buffering=0) as evdev:
        panel.Touch(evdev).tap('files')
    until(lambda: app.view == ('browse', 'files') and not app.display_pipeline.scanout.busy)
    if arm == 'candidate':
        assert page_count() == 1 and app.memory_pressure
    pressure_app['kib'] = 74 * 1024
    until(all_captured)
    rss('recovered')


if 'budget' in os.environ:
    import thumb_cache

    pressure_app = {'app': None, 'kib': 90 * 1024}
    production_update = main.App.update_screen

    def update_with_pressure(self, now):
        pressure_app['app'] = self
        return production_update(self, now)

    main.App.update_screen = update_with_pressure
    main.available_kib = thumb_cache.available_kib = lambda: pressure_app['kib']
