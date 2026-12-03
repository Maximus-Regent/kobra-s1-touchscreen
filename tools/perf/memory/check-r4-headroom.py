"""Replay the growth and foreground draw budgets on a five-minute model."""

from collections import OrderedDict
import json
import sys
from types import SimpleNamespace
from weakref import finalize

sys.path.insert(0, sys.argv[1])
import memory_budget as policy
import thumb_cache as thumbs


def check_reclaim_lifetime():
    """Stop at the requested watermark after the actual mappings unmap."""
    cache = thumbs.ThumbnailCache.__new__(thumbs.ThumbnailCache)
    cache._canvas_pixels = None
    cache.notify_eviction = None
    cache.lv = SimpleNamespace(_lvgl=SimpleNamespace(lv_image_cache_drop=lambda _: None))
    cache.entries = OrderedDict()
    cache.bytes = 5 * 64 * 1024
    released = 0

    def returned():
        nonlocal released
        released += 64

    for key in range(5):
        backing = thumbs.pixel_buffer(64 * 1024)
        finalize(backing, returned)
        cache.entries[key] = SimpleNamespace(
            pixels=backing, users=int(key == 0), source=SimpleNamespace(data_size=len(backing)))
    del backing
    thumbs.available_kib = lambda: 50000 + released
    cache.reclaim_for_visible(50128)
    assert released == 128 and tuple(cache.entries) == (0, 3, 4)


def replay(seconds=300):
    cache = thumbs.ThumbnailCache.__new__(thumbs.ThumbnailCache)
    cache.entries = OrderedDict()
    cache._canvas_pixels = None
    retained = transient = tint = 0
    low = 100 * 1024
    floor = policy.GROW_KIB + policy.GROW_MARGIN_KIB
    tile = 256 * 232 * 4
    serial = 0

    def available():
        return 71 * 1024 - retained - transient - tint

    def release(key):
        nonlocal retained
        retained -= cache.entries.pop(key).source.data_size // 1024

    cache._evict = release
    policy.available_kib = thumbs.available_kib = available
    policy.rss_kib = lambda: 40 * 1024 + retained + transient
    budget = policy.MemoryBudget(lambda: False)

    def sample():
        nonlocal low
        low = min(low, available())

    key = (256, 232)
    reserve = cache.preview_reserve(key)
    for tick in range(seconds * 10):
        if tick == 0:
            assert budget.can_grow(policy.TINT_RESERVE_KIB)
            tint = policy.TINT_RESERVE_KIB
            sample()
        elif tick == 15:
            tint = 0
        # Dwell for 180 seconds, then open Files every three seconds.
        if tick >= 1800 and tick % 30 == 0:
            cache.reclaim_for_visible(floor + thumbs.VISIBLE_WORK_KIB)
            transient = 9 * 1024 + 96  # Worst-case PNG, crop, alpha plane and tile.
            sample()
            transient = 0
        if not tint and (tick < 1800 or tick % 30 >= 20):
            raw_kib = 232
            if budget.can_grow(raw_kib + reserve):
                transient = raw_kib
                if budget.can_grow(reserve):
                    transient += reserve - tile // 1024
                    retained += tile // 1024
                    cache.entries[serial] = SimpleNamespace(
                        users=0, pixels=object(), source=SimpleNamespace(data_size=tile))
                    serial += 1
                sample()
                transient = 0
        if tick == 1799:
            dwell = available()
    assert low >= 45 * 1024, low
    assert floor <= dwell <= policy.GROW_KIB + 2 * 1024, dwell
    print(json.dumps(dict(seconds=seconds, dwell_available_kib=dwell,
                          minimum_available_kib=low, published_previews=serial)))


if __name__ == '__main__':
    check_reclaim_lifetime()
    replay()
