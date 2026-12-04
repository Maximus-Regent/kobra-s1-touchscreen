"""Layout and captions for the Print speed controls."""

CAPTION_WIDTH = 88
SPEED_PRESETS = (50, 75, 100, 125, 150)
PRESET_FACTORS = frozenset(percent / 100 for percent in SPEED_PRESETS)


def speed_caption(percent, setting):
    return 'Setting…' if setting else '%d%%' % percent


def current_speed_label(panel):
    from ui_type import TX2, lh, text, ty

    header_center = 20 + lh('title') // 2
    return text(panel, '', 356, ty(header_center, 'body_s'), 'body_s', TX2, width=220, align='right')


def update_current_speed(label, factor):
    caption = 'Current %d%%' % round(factor * 100)
    if label.get_text() == caption:
        return False
    label.set_text(caption)
    return True
