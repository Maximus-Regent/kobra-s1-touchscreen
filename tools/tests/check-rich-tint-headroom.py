#!/usr/bin/env python3
"""Check rich tint disk admission, retry timing and the live frame data."""
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch


APP = Path(__file__).resolve().parents[2] / 'app'
sys.path[:0] = [os.environ['KOBRA_HOST_LVGL'], str(APP)]

import hero3d
from hero3d import Hero3D, _Assets, _FrameReader
import rich_tints


def run():
    signature = 'e53935'
    mib = 1024 * 1024
    with tempfile.TemporaryDirectory(prefix='kobra-rich-tint-') as directory:
        hero = Hero3D.__new__(Hero3D)
        hero.ok = True
        hero.assets = _Assets(APP / 'hero' / 'kobra_printer')
        hero.cache_dir = Path(directory) / 'cache'
        hero.cache_worker = None
        hero.cache_sig = signature
        worker = Path(directory) / 'worker'
        worker.touch(mode=0o700)
        free = SimpleNamespace(free=64 * mib - 1)
        controller = rich_tints.RichTints(hero, can_grow=lambda _: True)
        wanted = (signature,)
        with (patch.object(rich_tints, 'WORKER', worker),
              patch.dict(os.environ, KOBRA_HERO_TINT_WORKER='1'),
              patch.object(rich_tints.shutil, 'disk_usage', return_value=free) as disk_usage,
              patch.object(rich_tints.subprocess, 'Popen') as launch):
            controller.service(100, wanted)
            assert controller.defer_until == 130
            assert controller.disk_parked
            assert hero.cache_worker is None and not rich_tints.rich_source(hero.cache_dir, signature).exists()
            hero._locate_cache()
            assert hero.cache_path is None
            frame = _FrameReader(hero.assets)((0, True, int(signature, 16), hero.cache_path))
            assert frame.error is None and not frame.baked and any(layer[0] == 1 for layer in frame.layers)

            free.free = 64 * mib
            for step in range(1, 120):
                controller.service(100 + step / 4, wanted)
            disk_usage.assert_called_once()
            launch.assert_not_called()

            controller.service(130, wanted)
            assert not controller.disk_parked
            assert disk_usage.call_count == 2
            launch.assert_called_once()
            assert hero.cache_worker is launch.return_value

            launch.reset_mock()
            hero.cache_worker = None
            hero.worker_retry = 0
            hero.color = int(signature, 16)
            hero.is_printing = lambda: False
            hero._tint_memory = lambda _: True
            free.free = 64 * mib - 1
            with (patch.object(hero3d, 'NATIVE_TINT', worker),
                  patch.object(hero3d.time, 'monotonic', return_value=150)):
                hero.poll_tint(hero.color)
                assert hero.worker_retry == 180
                launch.assert_not_called()
    print('rich tint stays live below 64 MiB, retries after 30 s, and admits at 64 MiB')


if __name__ == '__main__':
    run()
