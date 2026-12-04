"""Admission and hysteresis for speculative UI allocations."""
import logging
import os
from threading import Event, Thread
import time

from kms_display import SIZE as SCANOUT_BYTES, available_kib


MIB = 1024
GROW_KIB = 48 * MIB
GROW_MARGIN_KIB = 1 * MIB
TINT_START_KIB = 52 * MIB
TINT_RESERVE_KIB = TINT_START_KIB - GROW_KIB - GROW_MARGIN_KIB
TINT_CANCEL_KIB = 46 * MIB
TINT_ABORT_KIB = 44 * MIB
SHED_KIB = 44 * MIB
HARD_KIB = 40 * MIB
CEILING_KIB = 90 * MIB
REARM_KIB = 4 * MIB
SAMPLE_INTERVAL = .5
PAGE_KIB = os.sysconf('SC_PAGE_SIZE') // 1024
SOFT_SHED, HARD_SHED, LEAN_SHED = 1, 2, 3
SURFACE_SHED_ORDER, THUMBNAIL_SHED_ORDER, FILES_SHED_ORDER = 5, 10, 11
SPOOL_SHED_ORDER = 12
GLYPH_SHED_ORDER, HERO_SHED_ORDER, HERO_FACE_SHED_ORDER, RAIL_SHED_ORDER = 20, 30, 31, 40
SHED_FAILURE_LIMIT = 3
log = logging.getLogger('ui.memory')

# PSI is optional in the kernel. A missing file selects the MemAvailable
# trend fallback for this process without repeatedly probing procfs.
try:
    _PSI_FD = os.open('/proc/pressure/memory', os.O_RDONLY)
except OSError:
    _PSI_FD = None


def rss_kib():
    with open('/proc/self/statm') as statm:
        return int(statm.read().split()[1]) * PAGE_KIB


def psi_avg10():
    if _PSI_FD is None:
        return None
    try:
        for row in os.pread(_PSI_FD, 256, 0).splitlines():
            if row.startswith(b'some '):
                return float(next(value[6:] for value in row.split() if value.startswith(b'avg10=')))
    except (OSError, ValueError, StopIteration):
        pass
    return None


def register_asset_caches(app, thumbnails, *, home, files):
    """Register the optional assets owned by the current app."""
    from file_title import clear_title_layouts
    from files_motion import grid_cost_kib
    import spool_pixels

    budget = app.memory_budget

    # LEAN limits speculative work. Active crossfades and glyphs can still
    # serve the visible screen, so clearing either is reserved for pressure.
    def shed_surfaces(_level):
        if budget.level:
            app.surfaces.clear_copies()

    def shed_previews(_level):
        if budget.level or not app.lean_cache_shed:
            thumbnails.shed_unpinned()

    def shed_files(_level):
        if budget.level or not app.lean_cache_shed:
            if (screen := app.screens.get(files)) is not None:
                if (screen.files_drag_x or
                        screen.files_drag_surface._pointer in app.surfaces.motion.tracks):
                    return False
                app.clear_files_preview(screen)
            clear_title_layouts(app)
            if app.view != files:
                app.files_thumbs.request({}, 0)
            app.files_thumbs.shed_unpinned()

    def shed_glyphs(_level):
        if budget.level and app.glyph_warmup.shed():
            app.heap_trim.request(after_shed=True)

    def shed_spools(_level):
        if budget.level:
            spool_pixels.shed()

    def home_hero():
        return getattr(app.screens.get(home), 'hero3d', None)

    def hero_cost():
        hero = home_hero()
        return hero.frame_cache_bytes // 1024 if hero is not None else 0

    def shed_hero(_level):
        if (hero := home_hero()) is not None:
            hero.shed_frames()

    def face_cost():
        hero = home_hero()
        return (hero.display_cache_bytes + 1023) // 1024 if hero is not None else 0

    def shed_face(_level):
        # A live face can keep updating while LEAN. Drop its workspace under pressure.
        if budget.level and (hero := home_hero()) is not None:
            hero.shed_display()

    budget.register_cache('surface copies', order=SURFACE_SHED_ORDER,
                          cost_kib=lambda: sum(app.surfaces.copies.values()) * 4 // 1024, shed=shed_surfaces)
    budget.register_cache('thumbnail previews', order=THUMBNAIL_SHED_ORDER,
                          cost_kib=lambda: thumbnails.bytes // 1024, shed=shed_previews)
    budget.register_cache('Files grid', order=FILES_SHED_ORDER,
                          cost_kib=lambda: app.files_thumbs.ready_kib + grid_cost_kib(app, files), shed=shed_files)
    budget.register_cache('spool images', order=SPOOL_SHED_ORDER,
                          cost_kib=lambda: (spool_pixels.cached_bytes() + 1023) // 1024, shed=shed_spools)
    # TinyTTF does not expose the current native glyph footprint.
    budget.register_cache('glyphs', order=GLYPH_SHED_ORDER, cost_kib=lambda: 0, shed=shed_glyphs)
    budget.register_cache('hero frames', order=HERO_SHED_ORDER, cost_kib=hero_cost, shed=shed_hero)
    budget.register_cache('hero status face', order=HERO_FACE_SHED_ORDER, cost_kib=face_cost, shed=shed_face)


def register_rail_cache(app):
    rail = app.snapshots

    def shed(level):
        if level != LEAN_SHED:
            return rail.shed_snapshots(limit=3 if level == SOFT_SHED else 1)
        if not rail.shed_snapshots(limit=0):
            # Replace a borrowed front snapshot with a regular scanout page.
            app.scr.invalidate()
            app.disp.get_refr_timer().ready()
            return False
        return True

    app.memory_budget.register_cache('rail snapshots', order=RAIL_SHED_ORDER,
                                     cost_kib=lambda: len(rail.entries) * SCANOUT_BYTES // 1024, shed=shed)


class MemoryBudget:
    def __init__(self, lean_requested):
        self.lean_requested = lean_requested
        self.level = 0
        self.previous = None
        self.sample_at = 0.0
        self.growth_blocked_at = None
        self.stopped = Event()
        self._caches = {}
        self._shed_failures = {}
        self._logged_shed_errors = set()

    def register_cache(self, name, *, order, cost_kib, shed):
        """Register a UI-thread cache.

        Lower order sheds first, with names breaking ties. cost_kib() is an
        O(1) estimate of the cache's current footprint, including pinned
        entries. shed(level) releases optional entries and returns False if a
        borrowed entry needs another attempt. Exceptions never request a
        retry and three consecutive failures disable a registration until
        it is removed. Use can_grow(extra_kib) before
        allocating. Current cost is already reflected in the system readings.
        """
        if name in self._caches:
            raise ValueError(f'Cache already registered: {name}')
        self._caches[name] = order, cost_kib, shed

    def unregister_cache(self, name):
        """Remove a UI-thread registration when its owner is retired."""
        self._caches.pop(name, None)
        self._shed_failures.pop(name, None)
        self._logged_shed_errors = {error for error in self._logged_shed_errors if error[0] != name}

    def cache_costs_kib(self):
        return {name: cost() for name, (_, cost, _) in self._caches.items()}

    def shed_caches(self, level):
        """Run on the UI thread once input and scanout are idle."""
        complete = True
        reclaimed = 0
        for name, (_, cost, shed) in sorted(self._caches.items(), key=lambda item: (item[1][0], item[0])):
            failures = self._shed_failures.get(name, 0)
            if failures >= SHED_FAILURE_LIMIT:
                continue
            try:
                before = cost()
                if shed(level) is False:
                    complete = False
                reclaimed += max(0, before - cost())
            except Exception as error:
                failure = name, type(error), str(error)
                if failure not in self._logged_shed_errors:
                    self._logged_shed_errors.add(failure)
                    log.exception('Memory cache %s could not shed: %s', name, error)
                failures += 1
                self._shed_failures[name] = failures
                if failures == SHED_FAILURE_LIMIT:
                    log.error('Quarantined memory cache %s after %d consecutive failures', name, failures)
            else:
                self._shed_failures.pop(name, None)
        return complete, reclaimed

    def start(self, notify):
        def watch():
            try:
                os.setpriority(os.PRIO_PROCESS, 0, 19)
            except OSError:
                pass
            tint_low = False
            while not self.stopped.is_set():
                level = self.level
                now = time.monotonic()
                self.sample(now)
                blocked = self.growth_blocked_at
                available = self.previous[1] if self.previous is not None else 0
                recovered = not self.level and blocked is not None and available > blocked + REARM_KIB
                cancel_tint = available < TINT_CANCEL_KIB
                if self.level != level or recovered or (cancel_tint and not tint_low):
                    notify()
                tint_low = cancel_tint
                self.stopped.wait(max(.001, self.sample_at - time.monotonic()))

        Thread(target=watch, name='ui-memory', daemon=True).start()

    def sample(self, now):
        if now < self.sample_at:
            return
        self.sample_at = now + SAMPLE_INTERVAL
        available = available_kib()
        psi = psi_avg10()
        sinking = False
        if psi is None and self.previous is not None:
            then, last = self.previous
            elapsed = max(SAMPLE_INTERVAL, now - then)
            loss_rate = (last - available) / elapsed
            sinking = loss_rate >= 8 * MIB and available - loss_rate * 2 < SHED_KIB
        self.previous = now, available
        if available < HARD_KIB or rss_kib() >= CEILING_KIB:
            self.level = HARD_SHED
        elif available < SHED_KIB or sinking or (psi is not None and psi > 5):
            self.level = max(SOFT_SHED, self.level)
        elif available >= GROW_KIB:
            self.level = 0

    def can_grow(self, reserve_kib=0):
        if self.level or self.lean_requested():
            return False
        available = available_kib()
        if available < GROW_KIB + GROW_MARGIN_KIB + reserve_kib or rss_kib() + reserve_kib >= CEILING_KIB:
            self.growth_blocked_at = available
            return False
        return True
