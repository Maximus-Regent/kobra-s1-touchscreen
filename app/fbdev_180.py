"""Rotate LVGL damage into KMS pages, with a packed fbdev fallback."""
import atexit
import logging
import mmap
from pathlib import Path
import time

from kms_display import DRM_ERRORS, Scanout, TransitionRenderError
from kms_restore import restore_console


log = logging.getLogger('ui')


class DisplayPipeline:
    def __init__(self, lv, display, width, height, *, atomic=True, widget_event=None, touching=None):
        stride = width * 4
        size = stride * height
        sysfs = Path('/sys/class/graphics/fb0')
        expected = {'virtual_size': f'{width},{height}', 'stride': str(stride), 'pan': '0,0'}
        for name, value in expected.items():
            if (sysfs / name).read_text().strip() != value:
                raise ValueError(f'unexpected framebuffer {name}')

        ffi, native = lv.ffi, lv._lvgl
        fmt = lv.COLOR_FORMAT.XRGB8888.value
        rotation = lv.DISPLAY_ROTATION._180.value
        if native.lv_display_get_color_format(display._pointer) != fmt:
            raise ValueError('XRGB8888 framebuffer required')
        active = native.lv_display_get_buf_active(display._pointer)
        if not active or active.data_size < size:
            raise ValueError('one complete software frame must fit the draw buffer')
        # The fbdev driver owns this allocation for the life of the display.
        draw_pixels = active.data
        self.snapshot_scratch = draw_pixels
        rotate = native.lv_draw_sw_rotate
        is_last = native.lv_display_flush_is_last
        with open('/dev/fb0', 'r+b', buffering=0) as framebuffer:
            self.mapping = mmap.mmap(framebuffer.fileno(), size)
        self.pixels = ffi.from_buffer('uint8_t[]', self.mapping)
        self.lv, self.display = lv, display
        self.widget_event = widget_event
        self.touching = touching
        self.scanout = None
        self.atomic = atomic and (width, height) == (800, 480)
        self._retry_at = 0
        self._last_error = None
        self._redraw = self._paused = False

        @ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
        def flush(disp, area, pixels):
            try:
                if self._paused:
                    # An explicit lv_refr_now can consume this invalidation
                    # even though scanout is owned by the transition.
                    self._redraw = True
                    return
                a = area[0]
                if not (0 <= a.x1 <= a.x2 < width and 0 <= a.y1 <= a.y2 < height):
                    return
                w, h = a.x2 - a.x1 + 1, a.y2 - a.y1 + 1
                source_stride = native.lv_display_get_buf_active(disp).header.stride
                offset = (height - 1 - a.y2) * stride + (width - 1 - a.x2) * 4
                if self.scanout is not None:
                    try:
                        self.scanout.write(rotate_pixels, pixels, offset, w, h, source_stride, is_last(disp))
                        return
                    except DRM_ERRORS as error:
                        self._fallback(error)
                rotate_pixels(pixels, self.pixels + offset, w, h, source_stride, stride)
            finally:
                native.lv_display_flush_ready(disp)

        def rotate_pixels(pixels, dest, w, h, source_stride, dest_stride):
            rotate(pixels, dest, w, h, source_stride, dest_stride, rotation, fmt)

        @ffi.callback('void(lv_event_t *)')
        def defer_refresh(_event):
            # LVGL's own REFR_REQUEST handler resumes the timer on invalidation.
            # Keep it paused while a transition owns the display.
            if self._paused:
                display.get_refr_timer().pause()

        self.flush = flush
        self._defer_refresh = defer_refresh
        display.set_buffers(draw_pixels, None, size, lv.DISPLAY_RENDER_MODE.PARTIAL)
        display.set_flush_cb(self.flush)
        native.lv_display_add_event_cb(display._pointer, defer_refresh, lv.EVENT_CODE.REFR_REQUEST.value, ffi.NULL)
        atexit.register(self.close)
        self.retry()

    @property
    def drm_fd(self):
        return self.scanout.drm_fd if self.scanout is not None else None

    @property
    def flip_deadline(self):
        return self.scanout.service_deadline if self.scanout is not None else None

    @property
    def retry_deadline(self):
        return self._retry_at if self.atomic and self.scanout is None else None

    @property
    def mode(self):
        return 'KMS page flip' if self.scanout is not None else 'fbdev'

    def retry(self):
        if not self.atomic or self.scanout is not None or time.monotonic() < self._retry_at:
            return
        self._retry_at = time.monotonic() + 10
        try:
            self.scanout = Scanout(self.lv.ffi, self.mapping, rotate_xrgb180=True, touching=self.touching)
        except (*DRM_ERRORS, AttributeError, ValueError, MemoryError) as error:
            if str(error) != self._last_error:
                log.warning('Using single-page fbdev: %s', error)
                self._last_error = str(error)
        else:
            self._last_error = None
            self._redraw = True
            log.info('Using KMS page flips')

    def pause_flushes(self, *, wait=True):
        """Let a transition own scanout while preserving LVGL invalidations."""
        if self._paused:
            return True
        if self.scanout is None:
            return False
        if wait:
            try:
                self.scanout.wait_idle()
            except DRM_ERRORS as error:
                self._fallback(error)
                return False
        if self.scanout.busy:
            return False
        self._paused = True
        self.display.get_refr_timer().pause()
        return True

    def resume_flushes(self, *, redraw=True):
        if self._paused:
            self._paused = False
            self.display.get_refr_timer().resume()
            self._redraw |= redraw

    def _fallback(self, error):
        log.warning('Switching to single-page fbdev: %s', error)
        self.close()
        self.resume_flushes()
        self._retry_at = time.monotonic() + 10
        self._redraw = True

    def display_failed(self, error):
        self._fallback(error)

    def service(self):
        # LVGL disallows invalidation from inside a flush callback.
        if self.scanout is not None:
            try:
                self.scanout.service()
            except TransitionRenderError as error:
                log.warning('Finishing without a transition: %s', error)
            except DRM_ERRORS as error:
                self._fallback(error)
        if self._redraw and not self._paused:
            self._redraw = False
            self.lv.screen_active().invalidate()
            self.lv.layer_top().invalidate()
            self.display.get_refr_timer().ready()
            return True
        return False

    @property
    def native_transition(self):
        return self.scanout is not None and self.scanout.native_transition

    def service_rail_transition(self, input_fd, wake_fd, *, during_commit=False):
        if self.scanout is not None:
            try:
                self.scanout.service_rail_transition(input_fd, wake_fd, during_commit=during_commit)
            except TransitionRenderError as error:
                log.warning('Finishing without a transition: %s', error)
            except DRM_ERRORS as error:
                self._fallback(error)

    def present(self, *, wait_all=False, ready=False):
        if self.scanout is not None:
            try:
                return self.scanout.wait_idle() if wait_all else self.scanout.collect_flip(ready=ready)
            except TransitionRenderError as error:
                log.warning('Finishing without a transition: %s', error)
            except DRM_ERRORS as error:
                self._fallback(error)

    def close(self):
        scanout, self.scanout = self.scanout, None
        if scanout is not None:
            try:
                scanout.close()
            except DRM_ERRORS:
                log.exception('DRM restoration failed before closing the display')
                try:
                    restore_console()
                except (*DRM_ERRORS, ValueError):
                    log.exception('DRM restoration failed after closing the display')
