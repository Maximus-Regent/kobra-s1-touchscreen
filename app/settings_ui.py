"""Read-only version and Wi-Fi presentation for Settings."""

import lvgl as lv

from ui_type import IC_S, R_CARD, S, S2, TX2, TX3, box, fit_lines, icon, measure, text, text_font


def refresh_versions(app, firmware_label, rinkhals_label, width):
    checked = app.moon.versions_checked
    firmware, rinkhals = app.moon.versions
    state = checked, firmware, rinkhals
    if app.cache.get('settings_versions') == state:
        return False
    missing = 'Unavailable' if checked else 'Checking version…'
    for key, label, value in (
            ('firmware_version', firmware_label, 'Firmware ' + firmware if firmware else missing),
            ('rinkhals_version', rinkhals_label, rinkhals or missing)):
        face = text_font(value, 'caption')
        detail = fit_lines(value, width, lambda line: measure(line, 'caption', face), 1)[0]
        if app.cache.get(key) != detail:
            label.set_style_text_font(face, 0)
            app.setx(key, label, detail)
    app.cache['settings_versions'] = state
    return True


def strength(signal):
    return 'Strong' if signal > -60 else 'Fair' if signal > -72 else 'Weak'


def network(app):
    net = app.moon.net
    return net.get('ssid'), net.get('ip'), net.get('signal')


def mount_wifi(app, parent, width, region, tap, button):
    text_width = width - 104
    card = box(parent, 0, 0, width, 76, bg=S, r=R_CARD)
    icon(card, 'wifi', 16, 26, IC_S, TX2)
    icon(card, 'fwd', width - 16 - IC_S, 26, IC_S, TX2)
    text(card, 'Wi-Fi', 52, 3, 'body_s')
    summary = region(card, 52, 3, text_width, 70)
    tap(card, lambda: wifi_details(app, region, button), S2)

    def draw(parent, ssid, ip, signal):
        connected = bool(ssid or ip)
        name = ssid or ('Connected' if connected else 'Not connected')
        face = text_font(name, 'caption')
        line = fit_lines(name, text_width, lambda value: measure(value, 'caption', face), 1)[0]
        text(parent, line, 0, 23, 'caption', TX2, width=text_width, face=face)
        if signal is not None and ssid:
            text(parent, strength(signal), 88, 0, 'caption', TX3, width=text_width - 88, align='right')
        if connected:
            text(parent, ip or 'Getting an IP address…', 0, 45, 'caption', TX2 if ip else TX3,
                 width=text_width)

    def refresh():
        values = network(app)
        return summary.update(values, draw, *values)

    return refresh


def wifi_details(app, region, button):
    width = 552
    panel, close = app.open_overlay(100, 52, 600, 376, kind='sheet')
    text(panel, 'Wi-Fi details', 24, 18, 'title')
    values = region(panel, 24, 88, width, 200)
    for y, label in ((64, 'Network name'), (152, 'IP address'), (208, 'Signal strength')):
        text(panel, label, 24, y, 'label', TX2)
    button(panel, 24, 288, width, 64, 'Close', 's2', cb=close)

    def draw(parent, ssid, ip, signal):
        address = ip or ('Getting an IP address…' if ssid else 'Unavailable')
        dbm = 'Unavailable' if signal is None else f'{signal} dBm · {strength(signal)}'
        for y, value in ((0, ssid or 'Not connected'), (88, address), (144, dbm)):
            label = text(parent, value, 0, y, 'caption', width=width)
            label.set_long_mode(lv.LABEL_LONG_MODE.WRAP)
            label.set_height(lv.SIZE_CONTENT)

    def refresh():
        data = network(app)
        return values.update(data, draw, *data)

    app.overlay_update = refresh
    refresh()
    app.overlay.update_layout()
