"""Run the ARM uClibc allocator and kernel mapping pair in separate processes."""

import sys


def host(command):
    from subprocess import PIPE, Popen

    for layout in ('heap', 'mapped'):
        with Popen([*command, __file__, layout], stdin=PIPE, stdout=PIPE, text=True) as child:
            # Read the harness's own child from the host. QEMU virtualizes
            # the guest's smaps paths without the resident counters.
            phases = {}
            for expected in ('before', 'grown', 'lean'):
                assert child.stdout.readline().strip() == expected
                phases[expected] = sample(child.pid)
                print(layout, expected, *phases[expected], flush=True)
                child.stdin.write('\n')
                child.stdin.flush()
            assert child.wait() == 0
        if layout == 'mapped':
            assert phases['grown'][2] - phases['lean'][2] == 76
            assert phases['grown'][0] - phases['lean'][0] >= 12500


def sample(pid):
    rss = shared = count = 0
    pixel_map = False
    with open(f'/proc/{pid}/smaps') as smaps:
        for row in smaps:
            if '-' in row.split(' ', 1)[0]:
                pixel_map = '/dev/zero (deleted)' in row
            elif row.startswith('Rss:'):
                size = int(row.split()[1])
                rss += size
                if pixel_map and size:
                    shared += size
                    count += 1
    return rss, shared, count


if sys.argv[1] == 'host':
    host(sys.argv[2:])
    sys.exit()


import ctypes as ct

lib = ct.CDLL(None)
lib.mallopt(-1, -1)
lib.mallopt(-4, 0)
lib.malloc.argtypes, lib.malloc.restype = (ct.c_size_t,), ct.c_void_p
lib.free.argtypes = (ct.c_void_p,)
lib.mmap.argtypes = (ct.c_void_p, ct.c_size_t, ct.c_int, ct.c_int, ct.c_int, ct.c_long)
lib.mmap.restype = ct.c_void_p
lib.munmap.argtypes = (ct.c_void_p, ct.c_size_t)


def report(phase):
    print(phase, flush=True)
    assert sys.stdin.readline() == '\n'


layout = sys.argv[1]
report('before')
buffers = []
for size in [256 * 232 * 4] * 46 + [200 * 100 * 4] * 30:
    ptr = lib.mmap(None, size, 3, 0x21, -1, 0) if layout == 'mapped' else lib.malloc(size)
    assert ptr and ptr != ct.c_void_p(-1).value
    ct.memset(ptr, 1, size)
    buffers.append((ptr, size))
report('grown')
for ptr, size in buffers:
    if layout == 'mapped':
        assert lib.munmap(ptr, size) == 0
    else:
        lib.free(ptr)
report('lean')
