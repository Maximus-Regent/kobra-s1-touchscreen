"""Request feedback and captions for the Print speed controls."""

import math

SPEED_PRESETS = (50, 75, 100, 125, 150)
PRESET_FACTORS = frozenset(percent / 100 for percent in SPEED_PRESETS)
RECEIPT_SECONDS = 6.0  # Match the command error banner's reading window.
RECEIPTS = {
    'pending': 'Setting %d%%…',
    'failed': 'Couldn’t set %d%%',
    'sent': 'Sent %d%% · waiting for printer',
}


def speed_factor(state):
    factor = (state.get('gcode_move') or {}).get('speed_factor')
    try:
        factor = float(factor)
    except (TypeError, ValueError):
        return None
    return factor if math.isfinite(factor) and factor > 0 else None


def request_speed(app, percent, close):
    state_before = app.moon.state
    command = app.moon.send('gcode', key=('speed', percent), script='M220 S%d' % percent,
                            what='Speed %d%%' % percent)
    if command is not None:
        app.speed_request = app.print_seq, percent, command, speed_factor(state_before)
    close()


def receipt_deadline(app):
    request = app.speed_request
    if request is not None and request[0] == app.print_seq and request[2].finished:
        return request[2].finished_at + RECEIPT_SECONDS
    return math.inf


def feedback(app, factor, now):
    request = app.speed_request
    if request is None:
        return None, ''
    seq, percent, command, previous = request
    if seq != app.print_seq:
        app.speed_request = None
        return None, ''
    if not command.finished:
        return percent, 'pending'
    # A changed live value supersedes the finished receipt, including when
    # a lost reply was followed by telemetry confirming the requested speed.
    changed = factor is not None and factor != previous
    confirmed = not command.failed and factor == percent / 100
    if changed or confirmed or now >= command.finished_at + RECEIPT_SECONDS:
        app.speed_request = None
        return None, ''
    return percent, 'failed' if command.failed else 'sent'


def fit_print_caption(button):
    from ui_type import lh, lv

    inset = 8
    button.set_style_pad_hor(inset, 0)
    button.set_style_pad_column(inset, 0)
    button.subtitle.set_size(108, lh('caption'))
    button.subtitle.set_long_mode(lv.LABEL_LONG_MODE.DOTS)


def update_print_caption(app, label, state, now):
    from ui_type import BAD, TX2, lv_color

    factor = speed_factor(state)
    percent, phase = feedback(app, factor, now)
    if phase == 'pending':
        caption = '%d%%…' % percent
    elif phase == 'failed':
        caption = 'Set failed'
    elif phase == 'sent':
        caption = '%d%% sent' % percent
    else:
        caption = '—' if factor is None else '%d%%' % round(factor * 100)
    if app.cache.get('tune_speed') != caption:
        app.setx('tune_speed', label, caption)
        label.set_style_text_color(lv_color(BAD if phase == 'failed' else TX2), 0)


def speed_labels(panel):
    from ui_type import TX2, lh, text, ty

    header_center = 20 + lh('title') // 2
    current = text(panel, '', 356, ty(header_center, 'body_s'), 'body_s', TX2, width=220, align='right')
    status = text(panel, '', 24, ty(156, 'label'), 'label', TX2, width=552, align='center')
    return current, status


def update_speed_labels(app, current, status, factor, now):
    from ui_type import BAD, TX2, lv_color

    percent, phase = feedback(app, factor, now)
    caption = 'Current unavailable' if factor is None else 'Current %d%%' % round(factor * 100)
    changed = current.get_text() != caption
    if changed:
        current.set_text(caption)
    receipt = RECEIPTS[phase] % percent if phase else ''
    if status.get_text() != receipt:
        status.set_text(receipt)
        status.set_style_text_color(lv_color(BAD if phase == 'failed' else TX2), 0)
        changed = True
    return changed
