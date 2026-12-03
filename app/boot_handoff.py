"""Cooperate with the boot framebuffer writer, then reveal Home in place."""
from dataclasses import dataclass
import fcntl
import logging
import os
from pathlib import Path
import re
import time

from hero_layout import HOME_HERO_RECT
from waiting_art import PHASES, STATUS_X, STATUS_Y, STATUS_W, STATUS_H, STATUS_BYTES

log = logging.getLogger(__name__)
BOOT_VIEW = ('boot_handoff', 'boot_handoff')


class BootOwnershipError(RuntimeError):
    """The app cannot safely take ownership of the framebuffer."""


@dataclass(frozen=True)
class BootFrame:
    index: int
    monotonic_ns: int
    pack_id: str
    digest: str
    status: Path | None = None

    @classmethod
    def claim(cls):
        """Return only after the boot process can no longer write to fb0."""
        path = os.environ.get('KOBRA_BOOT_STAGE')
        if not path:
            return None
        try:
            stage = Path(path)
            pending = stage.with_name(stage.name + '.tmp')
            pending.write_text('handoff\n', encoding='ascii')
            pending.replace(stage)
            deadline = time.monotonic() + .75
            with stage.with_name(stage.name + '.lock').open('a') as lock:
                while True:
                    try:
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        if time.monotonic() >= deadline:
                            # Supervisor must terminate the player and retry without it.
                            raise BootOwnershipError('boot player still owns framebuffer')
                        time.sleep(.01)
                return cls._read(os.environ.get('KOBRA_BOOT_HANDOFF'))
        except OSError as exc:
            raise BootOwnershipError('boot player ownership lock unavailable') from exc

    @classmethod
    def _read(cls, receipt):
        if not receipt:
            return None
        try:
            with open(receipt, encoding='ascii') as handle:
                version, index, stamp, pack_id, digest = handle.read(200).split()
            index, stamp = int(index), int(stamp)
        except (OSError, ValueError):
            return None
        age = time.monotonic_ns() - stamp
        if (version == 'v1' and 0 <= index < 360 and 0 <= age < 3_000_000_000
                and (pack_id == '-' or re.fullmatch(r'[0-9a-f]{64}', pack_id))
                and re.fullmatch(r'[0-9a-f]{64}', digest)):
            status = Path(receipt + '.status')
            return cls(index, stamp, pack_id, digest, status if status.is_file() else None)
        return None


def waiting_for_printer(state):
    return not state.get('online') or (state.get('webhooks') or {}).get('state') == 'startup'


def native_image(lv, root, pixels, x, y, width, height):
    desc = lv.ffi.new('lv_image_dsc_t *')
    header = desc.header
    header.magic = 0x19
    header.cf = lv.COLOR_FORMAT.XRGB8888.value
    header.w, header.h, header.stride = width, height, width * 4
    desc.data_size = width * height * 4
    desc.data = pixels
    image = lv.image(root)
    image.set_pos(x, y)
    image._boot_source = desc, pixels
    lv._lvgl.lv_image_set_src(image._pointer, desc)
    image.remove_flag(lv.OBJ_FLAG.CLICKABLE | lv.OBJ_FLAG.SCROLLABLE)
    return image


def wait_status(assets, phase):
    try:
        with (Path(assets) / 'waiting.lvraw').open('rb') as source:
            source.seek(PHASES.index(phase) * STATUS_BYTES)
            pixels = source.read(STATUS_BYTES)
        return pixels if len(pixels) == STATUS_BYTES else None
    except OSError:
        return None


def wait_hero(assets, lv, index, digest=None):
    import hashlib

    _, _, width, height = HOME_HERO_RECT
    stride = width * 4
    size = stride * height
    try:
        with (Path(assets) / 'hero.raw').open('rb') as source:
            source.seek(index * size)
            scanout = source.read(size)
    except OSError:
        return None
    if len(scanout) != size:
        return None
    pixels = lv.ffi.new('uint8_t[]', size)
    lv._lvgl.lv_draw_sw_rotate(
        lv.ffi.from_buffer('const uint8_t[]', scanout), pixels,
        width, height, stride, stride, lv.DISPLAY_ROTATION._180.value,
        lv.COLOR_FORMAT.XRGB8888.value)
    if digest is None or hashlib.sha256(lv.ffi.buffer(pixels)).hexdigest() == digest:
        return pixels
    return None


class BootReveal:
    def __init__(self, lv, frame, app_root, widget_event, delete_widgets):
        self.lv = lv
        self.frame = frame
        self.assets = Path(app_root) / 'boot-assets'
        self.widget_event = widget_event
        self.delete_widgets = delete_widgets
        self.hero = None
        self.buffer = None
        self.bridge_image = self.bridge_status = None
        self.fade_root = self.fade_motion = self.fade_status = None
        self.fade_widgets = []
        if frame is None:
            return
        try:
            with (frame.status or self.assets / 'loading.lvraw').open('rb') as source:
                pixels = source.read(STATUS_BYTES + 1)
            if len(pixels) == STATUS_BYTES:
                self.buffer = lv.ffi.new('uint8_t[]', pixels)
        except (OSError, MemoryError):
            log.warning('Boot status pixels unavailable', exc_info=True)

    def use_wait_status(self, pixels):
        if self.buffer is not None and pixels is not None:
            self.buffer = self.lv.ffi.new('uint8_t[]', pixels)

    def _delete(self, obj):
        if obj is not None:
            self.delete_widgets(obj)

    def bridge(self, root):
        """Show the receipt's still while Moonraker is still producing its first state."""
        complete = False
        try:
            if self.buffer is None:
                return False
            lv = self.lv
            frame = self.frame
            pixels = wait_hero(self.assets, lv, frame.index, frame.digest)
            if pixels is None:
                return False
            self.bridge_image = native_image(lv, root, pixels, *HOME_HERO_RECT)
            self.bridge_status = native_image(lv, root, self.buffer, STATUS_X, STATUS_Y, STATUS_W, STATUS_H)

            def image_deleted(_event):
                self.bridge_image = None

            def status_deleted(_event):
                self.bridge_status = None

            delete = lv.EVENT_CODE.DELETE
            self.widget_event(self.bridge_image, image_deleted, delete)
            self.widget_event(self.bridge_status, status_deleted, delete)
            complete = True
            return True
        except (OSError, AttributeError, MemoryError):
            log.warning('Boot still unavailable', exc_info=True)
            return False
        finally:
            if not complete:
                self.cancel()

    def reveal(self, root, hero, motion, timing):
        armed = False
        try:
            if self.fade_root is root:
                armed = True
                return True
            if self.buffer is None or self.fade_root is not None or hero is None:
                return False
            self.hero = hero
            if hero.image is None and not hero.attach_home(root):
                return False
            image = hero.image
            if image is None or image.get_parent()._pointer != root._pointer:
                return False
            root.update_layout()
            if (image.get_x(), image.get_y(), image.get_width(), image.get_height()) != HOME_HERO_RECT:
                log.warning('Home hero placement differs from the boot asset')
                return False
            if not hero.adopt_boot_frame(self.frame):
                return False

            self.fade_root = root
            self._start_fade(root, motion, timing)
            armed = self.fade_status is not None
            return armed
        except Exception:
            log.exception('Home reveal could not start')
            return False
        finally:
            if not armed:
                self.cancel()

    def _start_fade(self, root, motion, timing):
        lv = self.lv
        x, y, w, h = HOME_HERO_RECT
        chrome = ((0, 0, x, 480), (x, 0, 800 - x, y), (x + w, y, 800 - x - w, h))
        for x, y, w, h in chrome:
            mask = lv.obj(root)
            self.fade_widgets.append(mask)
            mask.remove_style_all()
            mask.set_pos(x, y)
            mask.set_size(w, h)
            mask.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
            mask.add_flag(lv.OBJ_FLAG.CLICKABLE)
            mask.set_style_bg_color(lv.color_hex(0), 0)
            mask.set_style_bg_opa(255, 0)
        status = native_image(lv, root, self.buffer, STATUS_X, STATUS_Y, STATUS_W, STATUS_H)
        self.fade_widgets.append(status)
        self.fade_status, self.fade_motion = status, motion
        duration, ease = timing

        def status_deleted(_event):
            if self.fade_status is status:
                self.cancel(root_deleted=True)

        def draw(phase):
            try:
                status.set_style_image_opa(round(255 * (1 - ease(min(1., phase * 2)))), 0)
                mask_opacity = round(255 * (1 - ease(max(0., (phase - .25) / .75))))
                for mask in self.fade_widgets[:-1]:
                    mask.set_style_bg_opa(mask_opacity, 0)
                return True
            except Exception:
                self.cancel()
                raise

        self.widget_event(status, status_deleted, lv.EVENT_CODE.DELETE)
        motion.start(status, draw, (duration, None), done=lambda: self.cancel(resume=True), after_paint=True)

    def cancel(self, resume=False, root_deleted=False):
        self.fade_root = None
        status, self.fade_status = self.fade_status, None
        motion, self.fade_motion = self.fade_motion, None
        hero, self.hero = self.hero, None
        widgets, self.fade_widgets = self.fade_widgets, []
        if root_deleted:
            # LVGL is already deleting the reveal widgets along with their root.
            widgets.clear()
        widgets.extend((self.bridge_status, self.bridge_image))
        try:
            if motion is not None:
                motion.stop(status)
        finally:
            try:
                for widget in widgets:
                    try:
                        self._delete(widget)
                    except Exception:
                        log.exception('Boot widget cleanup failed')
            finally:
                self.bridge_status = self.bridge_image = None
                self.buffer = None
                if hero is not None:
                    hero.release_boot_frame(resume=resume)
