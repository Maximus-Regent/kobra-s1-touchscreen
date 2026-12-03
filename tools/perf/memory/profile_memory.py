"""App-only Linux residency and object counts for the host and panel."""
import ctypes
import gc
import json
import os
from pathlib import Path
import re
import sys
from collections import defaultdict


PROC = Path('/proc/self')
KEYS = ('Rss', 'Pss', 'Pss_Anon', 'Pss_File', 'Pss_Shmem', 'Anonymous',
        'Private_Dirty', 'Private_Clean', 'Shared_Clean', 'Swap')
HEADER = re.compile(r'^[0-9a-f]+-[0-9a-f]+\s+\S+\s+\S+\s+\S+\s+\S+(?:\s+(.*))?$')


def values(path):
    return {key: int(value.split()[0]) for line in path.read_text().splitlines()
            for key, sep, value in [line.partition(':')] if sep and key in KEYS}


def mapping_category(path):
    path = path.removesuffix(' (deleted)')
    if path.startswith('/dev/dri/') or path.startswith('/dev/dma_heap/'):
        return 'drm_dma'
    if path.startswith('/dev/fb'):
        return 'fbdev'
    if path.endswith(('.ttf', '.otf', '.woff', '.binfont')):
        return 'font_files'
    if 'turntable' in path or path.endswith(('.raw', '.pack')):
        return 'pixel_packs'
    if 'thumb' in path or path.endswith(('.png', '.jpg', '.jpeg', '.xrgb')):
        return 'thumbnail_files'
    if path == '[heap]':
        return 'brk_heap'
    if path.startswith('[stack'):
        return 'main_stack'
    if not path or path.startswith('[anon'):
        return 'anonymous_mappings'
    if path.startswith('/'):
        return 'executables_and_files'
    return 'other_mappings'


def mappings():
    totals = defaultdict(lambda: defaultdict(int))
    with (PROC / 'smaps').open() as report:
        for line in report:
            header = HEADER.match(line)
            if header:
                group = totals[mapping_category(header[1] or '')]
                continue
            key, sep, value = line.partition(':')
            if sep and key in KEYS:
                group[key] += int(value.split()[0])
    return totals


class Mallinfo(ctypes.Structure):
    _fields_ = [(name, ctypes.c_size_t) for name in
                'arena ordblks smblks hblks hblkhd usmblks fsmblks uordblks fordblks keepcost'.split()]


class Mallinfo32(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint) for name, _ in Mallinfo._fields_]


def allocator():
    libc = ctypes.CDLL(None)
    if not hasattr(libc, 'gnu_get_libc_version'):
        return {'libc': 'unknown', 'malloc_trim': hasattr(libc, 'malloc_trim')}
    libc.gnu_get_libc_version.restype = ctypes.c_char_p
    name = 'uClibc' if hasattr(libc, '__uClibc_main') else 'glibc'
    result = {'libc': name + ' ' + libc.gnu_get_libc_version().decode(),
              'malloc_trim': hasattr(libc, 'malloc_trim')}
    if hasattr(libc, 'mallinfo2'):
        libc.mallinfo2.restype = Mallinfo
        info = libc.mallinfo2()
    elif ctypes.sizeof(ctypes.c_void_p) == 4 and hasattr(libc, 'mallinfo'):
        libc.mallinfo.restype = Mallinfo32
        info = libc.mallinfo()
    else:
        return result
    result.update({name: getattr(info, name) for name, _ in Mallinfo._fields_})
    return result


def snapshot(app, module, *, detailed=False):
    lv = module.lv
    native = lv._lvgl
    roots = {node.root._pointer for node in getattr(app, 'screens', {}).values()}
    roots.update(item._pointer for item in (app.scr, lv.layer_top()) if item is not None)
    nodes = list(roots)
    for node in nodes:
        for idx in range(native.lv_obj_get_child_count(node)):
            nodes.append(native.lv_obj_get_child(node, idx))
    result = values(PROC / 'smaps_rollup') if (PROC / 'smaps_rollup').exists() else values(PROC / 'status')
    if not result:
        result = {key: sum(group[key] for group in mappings().values()) for key in KEYS}
    frozen = gc.get_freeze_count()
    result.update(objects=len(gc.get_objects()) + frozen, gc_frozen=frozen, allocated_blocks=sys.getallocatedblocks(),
                  lvgl_widgets=len(nodes), retained_roots=len(roots),
                  cffi_objects=len(getattr(lv, '_objects', {})), fonts=len(module._fonts),
                  taps_bound=len(getattr(module, 'TAPS', {})),
                  oom_score=int((PROC / 'oom_score').read_text()),
                  oom_score_adj=int((PROC / 'oom_score_adj').read_text()))
    active = native.lv_display_get_buf_active(app.disp._pointer)
    if active != lv.ffi.NULL:
        result['active_draw_buffer_bytes'] = active.data_size
    memory = {'MemAvailable', 'CmaAllocated', 'CmaReleased', 'CmaFree'}
    result['system_kib'] = {key: int(value.split()[0]) for line in Path('/proc/meminfo').read_text().splitlines()
                            for key, _, value in [line.partition(':')] if key in memory}
    if detailed:
        result['mappings_kib'] = mappings()
        result['malloc_bytes'] = allocator()
        result['font_instances'] = sorted(f'{weight}:{size}' for size, weight in module._fonts)
    return result


def report(**record):
    print(json.dumps(record, sort_keys=True), flush=True)
