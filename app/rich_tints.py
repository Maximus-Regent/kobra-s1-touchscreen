"""Warm one on-flash tint pack at a time for the filament in the ACE."""
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from filament_color import dark_tube
from memory_budget import GROW_KIB, GROW_MARGIN_KIB, TINT_ABORT_KIB, TINT_CANCEL_KIB, TINT_RESERVE_KIB, available_kib


log = logging.getLogger('ui')
SIGNATURE = re.compile(r'[0-9a-f]{6}\Z')
WORKER = Path(__file__).with_name('hero_tint_worker')
BASE_FRAME_PIXELS = 336 * 428


def worker_reserve_kib(assets):
    # The native worker holds two decoded buffers and one encoded buffer.
    extra_pixels = max(0, assets.width * assets.height - BASE_FRAME_PIXELS)
    return TINT_RESERVE_KIB + (extra_pixels * 12 + 1023) // 1024


def loaded_colours(mmu):
    if not mmu:
        return ()
    colours = mmu.get('gate_color') or ()
    states = mmu.get('gate_status') or ()
    signatures = []
    for index, (colour, state) in enumerate(zip(colours, states)):
        if index == 4:
            break
        if state in (0, None, -1) or not isinstance(colour, str):
            continue
        signature = colour.lower().lstrip('#')[:6]
        # Dark colours need the live rim, which the baked worker doesn't draw.
        if signature not in signatures and SIGNATURE.fullmatch(signature) and not dark_tube(int(signature, 16)):
            signatures.append(signature)
    return tuple(signatures)


def rich_source(directory, signature):
    return directory / 'rich' / signature / signature


class RichTints:
    def __init__(self, hero, can_grow):
        self.hero = hero
        self.can_grow = can_grow
        self.wanted = ()
        self.complete = set()
        self.defer_until = 0.0

    def _marker(self, signature):
        directory = self.hero.cache_dir
        for source in (rich_source(directory, signature), directory / signature):
            try:
                if (source / 'complete').read_text().strip() == self.hero.assets.identity:
                    return True
            except OSError:
                pass
        return False

    def ready(self):
        return (not self.hero.ok or not self.hero.assets.compressed or not os.access(WORKER, os.X_OK) or
                os.environ.get('KOBRA_HERO_TINT_WORKER') == '0' or
                all(signature in self.complete for signature in self.wanted))

    def service(self, now, wanted):
        hero = self.hero
        if (not hero.ok or not hero.assets.compressed or not os.access(WORKER, os.X_OK) or not hero.assets.identity or
                os.environ.get('KOBRA_HERO_TINT_WORKER') == '0'):
            return
        if wanted != self.wanted:
            self.wanted = wanted
            self.complete = {signature for signature in wanted if self._marker(signature)}
        worker = hero.cache_worker
        if worker is not None:
            status = worker.poll()
            if status is None:
                if hero.worker_sig not in wanted or available_kib() < TINT_CANCEL_KIB:
                    hero.stop_tint()
                    self.defer_until = now + 10
                return
            if self._marker(hero.worker_sig):
                self.complete.add(hero.worker_sig)
                hero._locate_cache()
            elif not hero.worker_stopping:
                self.defer_until = now + 10
            hero.cache_worker = None
        if self.ready() or now < self.defer_until:
            return
        reserve_kib = worker_reserve_kib(hero.assets)
        if not self.can_grow(reserve_kib):
            return
        signature = next(item for item in wanted if item not in self.complete)
        try:
            from hero_tint import worker_command, worker_plan

            root = hero.cache_dir / 'rich'
            root.mkdir(parents=True, exist_ok=True)
            for old in root.iterdir():
                if old.name not in wanted and SIGNATURE.fullmatch(old.name) and not old.is_symlink():
                    shutil.rmtree(old)
            if shutil.disk_usage(root).free < 32 * 1024 * 1024:
                self.defer_until = now + 30
                return
            cache = root / signature
            cache.mkdir(exist_ok=True)
            with tempfile.TemporaryFile(dir=cache) as plan:
                worker_plan(hero.assets, plan)
                if not self.can_grow(reserve_kib):
                    return
                hero.cache_worker = subprocess.Popen(
                    worker_command(WORKER, hero.assets, cache, signature, os.getpid()),
                    stdin=plan, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    env={**os.environ, 'KOBRA_TINT_MIN_KIB': str(TINT_ABORT_KIB),
                         'KOBRA_TINT_GROW_KIB': str(GROW_KIB + GROW_MARGIN_KIB)})
            hero.worker_sig = signature
            hero.worker_stopping = False
        except (ImportError, OSError, ValueError) as error:
            log.warning('Rich tint prewarm unavailable: %s', error)
            self.defer_until = now + 30
