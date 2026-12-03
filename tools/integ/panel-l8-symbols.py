"""Read-only resolver probe for the deployed Python ctypes ABI."""
import ctypes as ct
import os
import sys


def attempt(name, call):
    print(name, flush=True)
    try:
        result = call()
    except Exception as error:
        print(f'  {type(error).__name__} {error!r}', flush=True)
        return None
    print(f'  {result!r}', flush=True)
    return result


def symbol(lib, name, args=None, result=ct.c_int):
    def resolve():
        value = getattr(lib, name)
        if args is not None:
            value.argtypes = args
            value.restype = result
        return value

    return attempt(name, resolve)


def lookups(vendor):
    util_path = os.path.join(vendor, 'libavutil.so.57')
    scale_path = os.path.join(vendor, 'libswscale.so.6')
    util = attempt(f'CDLL({util_path!r}, mode=RTLD_GLOBAL)', lambda: ct.CDLL(util_path, mode=ct.RTLD_GLOBAL))
    bgra = None
    if util is not None:
        get_format = symbol(util, 'av_get_pix_fmt', (ct.c_char_p,))
        if get_format is not None:
            bgra = attempt('av_get_pix_fmt(BGRA)', lambda: get_format(b'bgra'))
    scale = attempt(f'CDLL({scale_path!r})', lambda: ct.CDLL(scale_path))
    if scale is not None:
        get_context = symbol(scale, 'sws_getContext', (ct.c_int,) * 7 + (ct.c_void_p,) * 3, ct.c_void_p)
        free_context = symbol(scale, 'sws_freeContext', (ct.c_void_p,), None)
        symbol(scale, 'sws_scale', (ct.c_void_p, ct.POINTER(ct.c_void_p), ct.POINTER(ct.c_int), ct.c_int, ct.c_int,
                                    ct.POINTER(ct.c_void_p), ct.POINTER(ct.c_int)))
        if get_context is not None and free_context is not None and bgra is not None and bgra >= 0:
            context = attempt('sws_getContext(256x256 BGRA to 200x200 BGRA)',
                              lambda: get_context(256, 256, bgra, 200, 200, bgra, 0x200, None, None, None))
            if context:
                attempt('sws_freeContext(context)', lambda: free_context(context))
    png = attempt("CDLL('libpng16.so.16')", lambda: ct.CDLL('libpng16.so.16'))
    if png is not None:
        for name in ('png_image_begin_read_from_file', 'png_image_finish_read', 'png_image_free'):
            symbol(png, name)
    libc = attempt('CDLL(None)', lambda: ct.CDLL(None))
    if libc is not None:
        symbol(libc, 'malloc_trim', (ct.c_size_t,))


def main():
    args = sys.argv[1:]
    vendor = '/ac_lib/lib/third_lib'
    if args[:1] == ['--vendor']:
        vendor, args = args[1], args[2:]
    if not args:
        lookups(vendor)
        return

    mode, lvgl, drm, snapshot, instant, transition = args
    if mode != '--app-env':
        raise ValueError(f'Unknown diagnostic mode {mode!r}')
    print(f'Python: {sys.executable!r}, sys.path={sys.path!r}', flush=True)
    for key in ('LD_LIBRARY_PATH', 'LD_PRELOAD', 'PYTHONPATH'):
        print(f'{key}={os.environ.get(key)!r}', flush=True)
    loaded = [attempt(f'CDLL({path!r}, mode={mode})', lambda: ct.CDLL(path, mode=mode))
              for path, mode in ((lvgl, ct.RTLD_LOCAL), (drm, ct.RTLD_LOCAL), (lvgl, ct.RTLD_GLOBAL),
                                 (snapshot, ct.RTLD_LOCAL), (instant, ct.RTLD_LOCAL), (transition, ct.RTLD_LOCAL))]
    from _thread import allocate_lock, start_new_thread
    done = allocate_lock()
    done.acquire()

    def worker():
        try:
            lookups(vendor)
        finally:
            done.release()

    start_new_thread(worker, ())
    done.acquire()
    del loaded


if __name__ == '__main__':
    main()
