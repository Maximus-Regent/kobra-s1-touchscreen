"""Run the app's idle trim against representative RICH-to-LEAN allocations."""
import ctypes as ct
import os
import sys

from heap_trim import HeapTrim


class Mallinfo(ct.Structure):
    _fields_ = [(name, ct.c_int) for name in
                'arena ordblks smblks hblks hblkhd usmblks fsmblks uordblks fordblks keepcost'.split()]


class IdleTimer:
    paused = False

    def pause(self):
        self.paused = True


class Lv:
    @staticmethod
    def timer_create(*_):
        return IdleTimer()


class App:
    last_touch = float('-inf')
    touching = modal_open = lambda _self: False


def main(layout, cache_path):
    allocator = ct.CDLL(None)
    allocator.malloc.argtypes = (ct.c_size_t,)
    allocator.malloc.restype = ct.c_void_p
    allocator.free.argtypes = (ct.c_void_p,)
    allocator.free.restype = None
    allocator.mallinfo.restype = Mallinfo
    allocator.mmap.argtypes = (ct.c_void_p, ct.c_size_t, ct.c_int, ct.c_int, ct.c_int, ct.c_long)
    allocator.mmap.restype = ct.c_void_p
    allocator.munmap.argtypes = (ct.c_void_p, ct.c_size_t)
    allocator.munmap.restype = ct.c_int

    def malloc(size):
        ptr = allocator.malloc(size)
        assert ptr
        ct.memset(ptr, 1, size)
        return ptr, size

    def map_file(size, slot):
        fd = os.open(cache_path, os.O_RDWR)
        try:
            ptr = allocator.mmap(None, size, 3, 1, fd, slot * 256 * 1024)
            assert ptr not in (None, ct.c_void_p(-1).value)
            ct.memset(ptr, 1, size)
            return ptr, size
        finally:
            os.close(fd)

    def snap(phase):
        with open('/proc/self/smaps_rollup') as info:
            rss = next(int(row.split()[1]) for row in info if row.startswith('Rss:'))
        stats = allocator.mallinfo()
        print(layout, phase, rss, stats.arena, stats.hblkhd, stats.uordblks, stats.keepcost, flush=True)

    def prepare(size, slot):
        return map_file(size, slot) if layout == 'mapped' else malloc(size)

    manager = HeapTrim()
    assert hasattr(allocator, '__uClibc_main') and manager.trim is not None
    manager.start(Lv(), App())
    trim = manager.trim
    calls = []

    def record(size):
        calls.append(trim(size))

    manager.trim = record
    # Resident allocator churn is represented by live small blocks. Keep
    # two Pipeline previews, the current six Files tiles and two hero banks.
    retained = [malloc(64 * 1024) for _ in range(64)]
    retained += [malloc(575232) for _ in range(2)]
    previews = (65536, 155648, 229376, 237568) * 3
    pinned = [prepare(size, i) for i, size in enumerate(previews[:2])]
    pinned += [prepare(80000, 12 + i) for i in range(6)]
    evict = [prepare(size, i + 2) for i, size in enumerate(previews[2:])]
    for i in range(12):
        evict.append(prepare(80000, 18 + i))
        if layout == 'fragmented' and i % 3 == 0:
            retained.append(malloc(4096))
    assert sum(previews) <= 2 * 1024 * 1024
    scratch, _ = malloc(4 * 1024 * 1024)
    allocator.free(scratch)  # The worker and its held result have completed.
    snap('rich')
    for ptr, size in reversed(evict):
        if layout == 'mapped':
            assert allocator.munmap(ptr, size) == 0
        else:
            allocator.free(ptr)
    snap('shed')
    manager._when_idle(manager.timer)
    assert calls and manager.timer.paused
    snap('trimmed')
    assert all(ct.c_ubyte.from_address(ptr).value == 1 for ptr, _ in (*pinned, *retained))
    print(layout, 'trim_return', calls[0])


if __name__ == '__main__':
    main(*sys.argv[1:])
