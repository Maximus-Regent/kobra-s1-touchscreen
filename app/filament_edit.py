"""Edit the selected ACE slot in a sheet, committing through printer readback."""

from colorsys import hsv_to_rgb, rgb_to_hsv

import lvgl as lv

from filament_color import dark_tube
from material_names import MATERIAL_GRADES, material_name
from moon import MoonError
from spool_pixels import preview_layers
from ui_type import (BAD, BG, CIRCLE, DIM, R_CARD, R_CTL, R_IN, S2, S3, SILVER, TX, TX2, TX3, TX_DISABLED_SUB,
                     box, fit_lines, icon, image_from_dsc, lv_color, measure, mix, rgb, ring_of, text, ty)


SWATCHES = (
    0x191B1E, 0xF5F4EF, 0x818892, 0xE7D6B7, 0xA16B47, 0xF3802B,
    0xE53935, 0xFED141, 0x3BA96B, 0x426DD8, 0xA356CC, 0xEB75A7,
)
# These canonical grades have exact temperature entries in Rinkhals.
COMMON_GRADES = ('PLA', 'PETG', 'ABS', 'ASA', 'TPU', 'PC')
GRADES = COMMON_GRADES + tuple(grade for grade in MATERIAL_GRADES if grade not in COMMON_GRADES)
PAGE_SIZE = 6
PAGE_COUNT = (len(GRADES) + PAGE_SIZE - 1) // PAGE_SIZE
TRACK_X, TRACK_W = 116, 324
RIGHT_X, RIGHT_W = 456, 296
# The stock binding redeclares PART for the textarea and hides LV_PART_KNOB.
SLIDER_KNOB = 0x30000


def _editable(moon, slot):
    # An app-driven view change can close the sheet while the worker is still saving.
    if (command := moon.command(('slot_info', slot))) is not None and not command.finished:
        return False, 'Saving…'
    return moon.slot_info_editable(slot)


def _status_lines(reason, width):
    if '\n' in reason:
        return reason
    return '\n'.join(fit_lines(reason, width, lambda value: measure(value, 'caption'), 2))


def install(app, view, region, button, tap, spool, event):
    entry = region(view.root, 236, 0, 104, 64)

    def open_editor(slot):
        editable, _ = _editable(app.moon, slot)
        gates = app.gates()
        if editable and app.sel_slot == slot and slot < len(gates) and gates[slot]['ok']:
            Editor(app, slot, gates[slot], region, button, tap, spool, event)

    def draw(parent, slot, editable, reason):
        if editable:
            target = button(parent, 0, 8, 104, 48, 'Edit', 'n', cb=lambda: open_editor(slot))
            target.set_ext_click_area(8)
            return
        disabled = box(parent, 0, 8, 104, 48, bg=DIM, r=R_CTL)
        compact = (('reconnect', 'Offline'), ('finish the print', 'In print'), ('current action', 'ACE busy'),
                   ('moving', 'ACE busy'), ('dryer', 'Dryer on'), ('drying', 'Dryer on'),
                   ('load a spool', 'Slot empty'), ('read this spool', 'Tag scan'), ('rfid', 'RFID spool'),
                   ('report this spool', 'Checking'), ('ready', 'Not ready'))
        reason = next((label for key, label in compact if key in reason.casefold()),
                      reason if measure(reason, 'caption') <= 92 else 'Not ready')
        text(disabled, 'Edit', 0, 2, 'label', TX3, width=104, align='center')
        text(disabled, reason, 2, 23, 'caption', TX_DISABLED_SUB, width=100, align='center')

    def refresh():
        slot = app.sel_slot
        key = slot, *_editable(app.moon, slot)
        return entry.update(key, draw, *key, before=app.snapshot_widget_changing)

    view.parts.append(refresh)


def _gradient(obj, start, end):
    obj.set_style_bg_color(lv_color(start), 0)
    obj.set_style_bg_grad_color(lv_color(end), 0)
    obj.set_style_bg_grad_dir(lv.GRAD_DIR.HOR, 0)


def _hex(channels):
    r, g, b = (round(255 * channel) for channel in channels)
    return r << 16 | g << 8 | b


def _spool_preview(panel, fallback, color):
    try:
        layers = tuple(preview_layers(88))
    except OSError:
        disc = fallback(panel, 650, 16, 88, color)

        def tint(color):
            disc.set_style_bg_color(lv_color(color), 0)
            disc.set_style_border_color(lv_color(ring_of(color)), 0)

        return tint

    images = []
    for (dsc, pixels), tint_color in zip(layers, (color, color, TX3, SILVER, None)):
        image = image_from_dsc(panel, 650, 16, dsc)
        image._preview_pixels = dsc, pixels
        if tint_color is not None:
            image.set_style_image_recolor(lv_color(tint_color), 0)
            image.set_style_image_recolor_opa(255, 0)
        images.append(image)
    body, winding, rim, highlight, _ = images
    rim.set_style_image_opa(160, 0)
    highlight.set_style_image_opa(110, 0)

    def tint(color):
        body.set_style_image_recolor(lv_color(color), 0)
        winding.set_style_image_recolor(lv_color(mix(color, TX if dark_tube(color) else BG, .6)), 0)

    return tint


class Editor:
    def __init__(self, app, slot, gate, region, button, tap, spool, event):
        self.app, self.slot = app, slot
        self.button, self.tap = button, tap
        grade = material_name(gate['mat'])
        self.material = grade if grade in GRADES else None
        self.original = gate['c'], self.material
        self.color = gate['c']
        self.hsv = list(rgb_to_hsv(*(channel / 255 for channel in rgb(self.color))))
        self.command, self.error = None, ''
        self.page = GRADES.index(grade) // PAGE_SIZE if self.material else 0

        panel, self.close = app.open_overlay(16, 12, 768, 456, kind='sheet', dismiss=lambda: self.command is None)
        text(panel, f'Edit slot {slot + 1}', 16, 16, 'title')
        text(panel, 'Filament colour', 16, 52, 'label', TX2)
        self.swatches = {}
        self.preview_color = None
        self.gradient_colors = None
        for index, color in enumerate(SWATCHES):
            col, row = index % 6, index // 6
            tile = box(panel, 16 + col * 72, 80 + row * 72, 64, 64, bg=S2, r=R_CTL, outline=TX)
            tile.set_style_outline_opa(0, 0)
            box(tile, 8, 8, 48, 48, bg=color, r=R_IN, border=mix(color, TX if dark_tube(color) else BG, .26), bw=1)
            self.swatches[color] = tile
            tap(tile, lambda color=color: self.choose_color(color), S3, accept=self.idle)

        self.saturation = box(panel, TRACK_X + 16, 246 + 64, TRACK_W - 32, 16, bg=BG)
        self.brightness = box(panel, TRACK_X + 16, 246 + 128, TRACK_W - 32, 16, bg=BG)
        hue = (0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF, 0xFF0000)
        for index, (low, high) in enumerate(zip(hue, hue[1:])):
            left = index * (TRACK_W - 32) // 6
            right = (index + 1) * (TRACK_W - 32) // 6
            _gradient(box(panel, TRACK_X + 16 + left, 246, right - left, 16, bg=low), low, high)
        self.sliders = []
        for index, (label, maximum) in enumerate((('Hue', 360), ('Saturation', 255), ('Brightness', 255))):
            y = 222 + 64 * index
            text(panel, label, 16, y + ty(32, 'caption'), 'caption', TX2)
            slider = lv.slider(panel)
            slider.remove_style_all()
            slider.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
            slider.set_pos(TRACK_X, y)
            slider.set_size(TRACK_W, 64)
            slider.set_range(0, maximum)
            slider.set_style_pad_hor(16, 0)
            knob = SLIDER_KNOB
            slider.set_style_pad_all(-17, knob)
            slider.set_style_bg_color(lv_color(TX), knob)
            slider.set_style_bg_opa(255, knob)
            slider.set_style_radius(CIRCLE, knob)
            slider.set_style_border_color(lv_color(BG), knob)
            slider.set_style_border_opa(255, knob)
            slider.set_style_border_width(2, knob)
            event(slider, lambda _, i=index: self.adjust(i), lv.EVENT_CODE.VALUE_CHANGED)
            self.sliders.append(slider)

        self.tint_preview = _spool_preview(panel, spool, self.color)
        text(panel, 'Preview', RIGHT_X, 35, 'caption', TX2)
        self.hex = text(panel, '', RIGHT_X, 58, 'title', width=180)
        text(panel, 'Material', RIGHT_X, 112, 'label', TX2)
        self.chips = region(panel, RIGHT_X - 4, 140, RIGHT_W + 8, 216)
        self.actions = region(panel, RIGHT_X, 376, RIGHT_W, 64)
        self.status = text(panel, '', 16, 412, 'caption', TX2, width=424, lines=2)
        self.status_value = None
        self.paint_color(sync=True)
        self.app.overlay_update = self.refresh
        self.refresh()
        self.app.overlay.update_layout()

    def idle(self):
        return self.command is None

    def choose_color(self, color):
        if color != self.color:
            self.error = ''
        self.color = color
        self.hsv[:] = rgb_to_hsv(*(channel / 255 for channel in rgb(color)))
        self.paint_color(sync=True)
        self.refresh()

    def adjust(self, index):
        if not self.idle() or self.app.guard():
            return
        slider = self.sliders[index]
        self.hsv[index] = slider.get_value() / slider.get_max_value()
        color = _hex(hsv_to_rgb(*self.hsv))
        if color != self.color:
            self.error = ''
        self.color = color
        self.paint_color()
        self.refresh()

    def paint_color(self, *, sync=False):
        if sync:
            for slider, value in zip(self.sliders, self.hsv):
                slider.set_value(round(value * slider.get_max_value()), False)
        h, s, v = self.hsv
        gradients = (_hex(hsv_to_rgb(h, 0, v)), _hex(hsv_to_rgb(h, 1, v)), _hex(hsv_to_rgb(h, s, 1)))
        if gradients != self.gradient_colors:
            _gradient(self.saturation, *gradients[:2])
            _gradient(self.brightness, BG, gradients[2])
            self.gradient_colors = gradients
        if self.color != self.preview_color:
            if previous := self.swatches.get(self.preview_color):
                previous.set_style_outline_opa(0, 0)
            if selected := self.swatches.get(self.color):
                selected.set_style_outline_opa(255, 0)
            self.tint_preview(self.color)
            self.hex.set_text(f'#{self.color:06X}')
            self.preview_color = self.color

    def choose_material(self, grade):
        if grade != self.material:
            self.error = ''
        self.material = grade
        self.refresh()

    def page_by(self, direction):
        self.page += direction
        self.refresh()

    def draw_chips(self, parent, page, material, idle):
        first = page * PAGE_SIZE
        for index, grade in enumerate(GRADES[first:first + PAGE_SIZE]):
            x, y = 4 + index % 3 * 100, 4 + index // 3 * 72
            chip = box(parent, x, y, 96, 64, bg=S2 if idle else DIM, r=R_CARD,
                       outline=TX if material == grade else None)
            text(chip, grade, 0, ty(32, 'label'), 'label', TX if idle else TX3, width=96, align='center')
            if idle:
                self.tap(chip, lambda grade=grade: self.choose_material(grade), S3, accept=self.idle)

        for x, direction, name in ((4, -1, 'back'), (236, 1, 'fwd')):
            enabled = idle and 0 <= page + direction < PAGE_COUNT
            target = box(parent, x, 148, 64, 64, bg=S2 if enabled else DIM, r=R_CARD)
            icon(target, name, 20, 20, color=TX if enabled else TX3)
            if enabled:
                self.tap(target, lambda direction=direction: self.page_by(direction), S3, accept=self.idle)
        text(parent, f'{page + 1} / {PAGE_COUNT}', 72, 148 + ty(32, 'caption'), 'caption', TX2,
             width=160, align='center')

    def draw_actions(self, parent, pending, can_save):
        self.button(parent, 0, 0, 144, 64, 'Cancel', 'dim' if pending else 's2', cb=None if pending else self.close)
        self.button(parent, 152, 0, 144, 64, 'Saving…' if pending else 'Save',
                    'busy' if pending else 'pri' if can_save else 'dim', cb=self.save if can_save else None)

    def save(self):
        if not self.idle() or not self.material or (self.color, self.material) == self.original:
            return
        allowed, reason = _editable(self.app.moon, self.slot)
        if allowed:
            try:
                self.command = self.app.moon.set_slot_info(self.slot, rgb(self.color), self.material)
                self.error = ''
            except MoonError as error:
                self.error = str(error)
        else:
            self.error = reason
        self.refresh()

    def refresh(self):
        if self.command is not None and self.command.finished:
            if not self.command.failed:
                self.close()
                return True
            self.error = self.command.error or 'The printer could not save this slot.'
            if 'did not confirm' in self.error:
                self.error = 'The ACE did not confirm the change.\nThe printer may still apply it shortly.'
            moon = self.app.moon
            notice = moon.notice
            if notice is not None and len(notice) > 6 and notice[6] == ('slot_info', self.slot):
                moon.notice = None  # The sheet has taken ownership of this error.
            self.command = None

        idle = self.idle()
        allowed, reason = _editable(self.app.moon, self.slot) if idle else (False, '')
        can_save = allowed and self.material is not None and (self.color, self.material) != self.original
        changed = self.chips.update((self.page, self.material, idle), self.draw_chips, self.page, self.material, idle)
        changed = self.actions.update((not idle, can_save), self.draw_actions, not idle, can_save) or changed
        status = ('Waiting for printer confirmation…\nACE status can take time to update.' if not idle else self.error or
                  (reason if not allowed else 'Choose a material to save.' if not self.material else ''))
        value = idle, status, bool(self.error)
        if self.status_value is None or self.status_value[0] != idle:
            for control in (*self.sliders, *self.swatches.values()):
                (control.add_flag if idle else control.remove_flag)(lv.OBJ_FLAG.CLICKABLE)
                control.set_style_opa(255 if idle else 140, 0)
        if value != self.status_value:
            self.status_value = value
            self.status.set_text(_status_lines(status, 424))
            self.status.set_style_text_color(lv_color(BAD if value[2] else TX2), 0)
            changed = True
        return changed
