"""Render thumbnail feedback without changing the cached pixels."""

import time

import lvgl as lv

from files_motion import clear_grid_image
from files_thumb_layout import BAND, HEIGHT, WIDTH
from thumb_cache import thumbnail_source, thumbnail_variants
from ui_type import TX2, box, lh, preview_placeholder, text


GRACE_MS = 200
TINY_EDGE = 32


def low_resolution(metadata, sources):
    """Label a preview only when every possible source has known, small dimensions."""
    if not metadata or not sources:
        return False
    return all(0 < w <= TINY_EDGE and 0 < h <= TINY_EDGE
               for path, w, h in thumbnail_variants(metadata) if path in sources)


_loading_callback = None


def _show_loading(timer):
    status = lv.ffi.from_handle(lv._lvgl.lv_timer_get_user_data(timer))
    status.reveal()


def _timer_callback():
    # Bind lazily so App can also be imported by LVGL-free unit tests.
    global _loading_callback
    if _loading_callback is None:
        _loading_callback = lv.ffi.callback('void(lv_timer_t *)', _show_loading)
    return _loading_callback


class PreviewStatus:
    def __init__(self, well, width, height, widget_event, before_delay, *, band=0):
        self.well, self.width, self.height = well, width, height
        self.art_height = height - band
        self.before_delay = before_delay
        self.placeholder = preview_placeholder(well, width, self.art_height)
        self.placeholder.add_flag(lv.OBJ_FLAG.HIDDEN)
        self.caption = self.timer = self.handle = self.state = None
        widget_event(well, self.cancel, lv.EVENT_CODE.DELETE)

    def cancel(self, _event=None):
        if self.timer is not None:
            lv._lvgl.lv_timer_delete(self.timer)
            self.timer = self.handle = None

    def _caption(self, state):
        if state is None:
            if self.caption is not None:
                self.caption.add_flag(lv.OBJ_FLAG.HIDDEN)
            return
        narrow = self.width < WIDTH
        if state == 'loading':
            message = 'Loading\npreview…' if narrow else 'Loading preview…'
            y = (self.art_height - (2 if narrow else 1) * lh('caption')) // 2
        else:
            if narrow:
                message = 'Low-res\npreview'
            elif self.art_height < self.height:
                message = 'Low-res preview'
            else:
                message = 'Low-resolution preview'
            # Leave room for the native subject. The Files material chip
            # starts immediately below the caption.
            gap = 0 if self.art_height < self.height else 4
            y = self.art_height // 2 + TINY_EDGE // 2 + gap
        if self.caption is None:
            self.caption = text(self.well, message, 0, y, 'caption', TX2, width=self.width,
                                align='center', lines=2 if narrow else 1)
        else:
            self.caption.set_y(y)
            self.caption.set_text(message)
            self.caption.remove_flag(lv.OBJ_FLAG.HIDDEN)

    def reveal(self):
        if self.before_delay():
            self.cancel()
            self._caption('loading')
        elif self.timer is not None:
            lv._lvgl.lv_timer_set_period(self.timer, 32)

    def update(self, state, key=None, *, wait_ms=GRACE_MS):
        if (state, key) == self.state:
            return False
        self.state = state, key
        self.cancel()
        self._caption('small' if state == 'small' else None)
        if state == 'unavailable':
            self.placeholder.remove_flag(lv.OBJ_FLAG.HIDDEN)
        else:
            self.placeholder.add_flag(lv.OBJ_FLAG.HIDDEN)
        if state == 'pending':
            self.handle = lv.ffi.new_handle(self)
            self.timer = lv._lvgl.lv_timer_create(_timer_callback(), max(1, wait_ms), self.handle)
            if not self.timer:
                self.timer = self.handle = None
            elif wait_ms <= 0:
                self.reveal()
        return True


def file_preview_status(app, well, content, widget_event):
    def before_delay():
        if app.touching() or app.surfaces.motion.tracks:
            return False
        app.thumbnail_changing(well)
        clear_grid_image(app, content.get_parent())
        return True

    return PreviewStatus(well, WIDTH, HEIGHT, widget_event, before_delay, band=BAND)


def update_file_preview(status, key, metadata, sources, pixels, unavailable):
    if key is None:
        state = None
    elif pixels is not None:
        state = 'small' if low_resolution(metadata, sources) else None
    else:
        state = 'unavailable' if unavailable else 'pending'
    return status.update(state, key)


def draw_preview(parent, well, w, h, metadata, cache, widget_event, *, bg, radius, outside,
                 band, waiting_for, profile, delete_widgets):
    if metadata is None and waiting_for is None:
        return

    def before_publish():
        return cache.before_publish(well) if cache is not None else False

    def before_delay():
        if cache is not None and cache.touching():
            return False
        before_publish()
        return True

    def settled(state):
        if waiting_for is not None:
            parent._preview_wait = None
        status.update(state)

    source = thumbnail_source(metadata) if metadata and cache is not None else None
    image = lv.image(well) if source is not None else None
    status = PreviewStatus(well, w, h, widget_event, before_delay, band=band)
    if source is not None:
        image.remove_flag(lv.OBJ_FLAG.CLICKABLE)
        ready = 'small' if low_resolution(metadata, (source[0],)) else None

        def on_result(available):
            settled(ready if available else 'unavailable')

        started = time.monotonic() if profile is not None else None
        attached = cache.apply(image, *source, w, h, radius=radius, background=bg, outside=outside,
                               band=band, on_result=on_result, before_publish=before_publish)
        if profile is not None:
            profile('thumbnail cache request %.1fms' % ((time.monotonic() - started) * 1000))
        if attached:
            image.center()
            if status.state is not None:  # RAM cache hit
                return
        else:
            delete_widgets(image)
            settled('unavailable')
            return
    elif metadata is not None:
        settled('unavailable')
        return

    # Start and Print recreate this well when metadata arrives. Keep the
    # original deadline for the same file so that the caption cannot blink.
    now = time.monotonic()
    if waiting_for is not None:
        key, since = getattr(parent, '_preview_wait', None) or (None, now)
        parent._preview_wait = waiting_for, since if key == waiting_for else now
        now = (now - parent._preview_wait[1]) * 1000
    else:
        now = 0
    status.update('pending', wait_ms=GRACE_MS - int(now))
