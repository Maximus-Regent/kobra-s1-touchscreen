"""Shared pixel layout for boot and the app's waiting views."""
STATUS_X, STATUS_Y = 440, 176
STATUS_W, STATUS_H = 344, 128
STATUS_BYTES = STATUS_W * STATUS_H * 4
PHASES = ('starting', 'loading', 'printer_offline')
COPY = {
    'starting': ('Starting up…', ''),
    'connecting': ('Connecting to Wi-Fi', ''),
    'connected': ('Wi-Fi connected', ''),
    'offline': ('Still looking for Wi-Fi', 'The screen will open without it\nin a moment.'),
    'loading': ('Connecting to printer…', ''),
    'printer_offline': ('Printer offline', ''),
}
TITLE_X, TITLE_BASELINE = 48, 44
BODY_BASELINE = 76
