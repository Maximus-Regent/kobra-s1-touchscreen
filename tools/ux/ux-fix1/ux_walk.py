"""Reuse the Fable driver with stronger runout, network and label-fit assertions."""

import os
from pathlib import Path
import sys

root = Path('/home/z/kobra/scratch/review/fable-walk1/harness')
sys.path.insert(0, str(root))
import journeys

after = os.environ.get('UX_EXPECT_AFTER') == '1'


def fit(api, value, token='caption', *, text=None):
    label = api.find(value, exact=True)
    area = api.lv.area()
    label.get_coords(area)
    bounds = area._pointer[0]
    width, height = bounds.x2 - bounds.x1 + 1, bounds.y2 - bounds.y1 + 1
    rows = (text or value).split('\n')
    ink = max(api.M.measure(row, token) for row in rows)
    ink_height = api.M.text_font(text or value, token)._pointer.line_height * len(rows)
    assert 0 <= bounds.x1 <= bounds.x2 < 800 and 0 <= bounds.y1 <= bounds.y2 < 480, value
    assert ink <= width and ink_height <= height, (value, ink, width, ink_height, height)
    api.say('    FIT %r %dx%d within %dx%d' % (value, ink, ink_height, width, height))


def ux_recovery(s):
    p = s.printer
    s.wait(2.5)
    journeys.printing(p)
    s.wait(2)
    p.set(print_stats={'state': 'paused', 'message': 'Filament ran out on slot 2'},
          mmu={'reason_for_pause': 'Filament runout on slot 2', 'gate_status': [1, 0, 1, 0]})
    s.wait(1.8)
    s.shot('Print pause caused by runout')
    if after:
        fit(s, 'Out of filament', 'body_s')
        fit(s, 'Slot 2 · ran out')
        fit(s, 'Slot 2 ran out of filament.\nLoad a new spool on the Filament screen,\nthen tap Resume.', 'body')
    s.tap_text('Filament', exact=True)
    s.shot('Filament before the spool was replaced')
    if after:
        fit(s, 'Slot 2 · ran out')
        fit(s, 'Back to print', 'label')
        assert s.target('Back to print', exact=True)[2]
        assert not s.target('Load', exact=True)[2]
    p.set(mmu={'gate_status': [1, 1, 1, 0], 'gate_color': ['f5f5f5', '5479e6', 'ef9022', '']})
    s.wait(1.8)
    s.shot('Replacement spool in slot 2')
    if after:
        assert s.target('Load', exact=True)[2] and s.target('Unload', exact=True)[2]
        assert all(value != 'Feeding' for _, value in s.labels())
        p.post_delay = {'MMU_LOAD': 4}
        s.tap_text('Load', exact=True)
        assert p.take_posts() == ['POST /printer/gcode/script MMU_LOAD GATE=1']
        s.say('    ASSERT one existing guarded MMU_LOAD to fake, slot 2 only')
        s.shot('Runout load pending')
        s.tap_text('Back to print', exact=True)
        s.shot('Resume is disabled while the load is in flight')
        assert not s.target('Resume', exact=True)[2]
        s.wait(4.2)
        assert s.target('Resume', exact=True)[2]
        s.tap_text('Filament', exact=True)
        s.shot('Back to print remains visible with the successful-load banner')
        fit(s, 'Back to print', 'label')
        s.tap_text('Back to print', exact=True)
        assert s.app.view == ('print', 'print')
        s.tap_text('Resume', exact=True)
        assert p.take_posts() == ['POST /printer/print/resume']
        s.say('    ASSERT one existing Resume POST to fake after the load')
        s.tap_text('Filament', exact=True)
        assert not s.target('Load / unload', exact=True)[2]
        assert not p.take_posts()
        s.shot('Active printing still locks Load / unload')


def ux_settings(s):
    s.wait(2.5)
    s.NET.update(ssid='StudioWiFi-PrinterWorkshop-5G-NW', ip='192.0.2.246', signal=-65)
    journeys.rail(s, 'settings')
    s.wait(1.8)
    s.shot('Long SSID and complete IPv4 address')
    if after:
        ssid = next(value for _, value in s.labels() if value.startswith('StudioWiFi'))
        assert ssid.endswith('…'), ssid
        fit(s, ssid)
        fit(s, '192.0.2.246')
        for label in ('Wi-Fi', 'Storage', 'ACE Pro', 'Kobra S1 Combo'):
            assert not s.target(label, exact=True)[2]
    s.NET.update(ssid=None, ip=None, signal=None)
    s.app.moon._read_net()
    s.wait(1.2)
    s.shot('Disconnected Wi-Fi and setup hint')
    if after:
        fit(s, 'Not connected')
        fit(s, 'See printer guide for setup')


def ux_matching(s):
    s.wait(2.5)
    s.app.open_start(journeys.FILE)
    s.wait(2)
    s.shot('Gray PLA mapped to a slot actually holding orange PLA')
    if after:
        fit(s, 'Same material · different colour')
        fit(s, 'Slot 3 · Orange PLA', 'label')
        fit(s, 'Matches')
    s.tap_text('Slot 3')
    s.shot('Picker shows spools and match states')
    if after:
        fit(s, 'Material differs')
        fit(s, 'Orange PLA')
    s.tap_text('Slot 1', exact=True)
    s.shot('Material mismatch remains an amber warning with Start anyway on hold')
    if after:
        fit(s, 'PETG loaded')
        assert s.target('Start anyway', exact=True)[2]
        s.tap_text('Start anyway', exact=True)
        fit(s, 'Hold to confirm')
        assert not s.printer.take_posts()


for fn, start in ((ux_recovery, 200), (ux_settings, 210), (ux_matching, 220)):
    setattr(journeys, fn.__name__, fn)
    journeys.BASE[fn.__name__] = start


def check_step(s, name):
    if not after:
        return
    for label, value in s.labels():
        area = s.lv.area()
        label.get_coords(area)
        a = area._pointer[0]
        assert 0 <= a.x1 <= a.x2 < 800 and 0 <= a.y1 <= a.y2 < 480, (name, value, a.x1, a.y1, a.x2, a.y2)
    checks = {
        'step-07': [('Waiting for printer…', 'title')],
        'step-08': [('Almost ready…', 'title')],
        'step-19': [('Starting…', 'caption')],
        'step-21': [('52° → 60°', 'display'), ('Heating', 'caption')],
        'step-25': [('Paused by you · time left after you resume', 'body')],
        'step-32': [('Printing locks presets\n−/+ still work', 'caption')],
        'step-36': [('Hold to confirm', 'caption')],
        'step-49': [('Loading filament…', 'caption')],
        'step-55': [('Unloads slot 3', 'caption'), ('Dry all at 45°', 'caption')],
        'step-87': [('Bed up', 'caption'), ('Bed down', 'caption')],
        'step-89': [('Home the printer or try a smaller step.', 'body')],
        'step-92': [('Light off', 'label')],
        'step-98': [('Hold to confirm', 'caption')],
        'step-104': [('See printer guide for setup', 'caption')],
        'step-114': [('Can’t reach the printer service.\nIt usually recovers by itself.\nWait a minute or check Wi-Fi.', 'caption')],
        'step-119': [('A print was running.\nIt may still be running.', 'caption'), ('Printer address  192.168.1.42', 'caption')],
        'step-122': [('The nozzle didn’t heat up as expected', 'headline'), ('Scan for the\ntechnical log', 'caption')],
        'step-124': [('A temperature sensor stopped responding', 'headline'), ('Scan for the\ntechnical log', 'caption')],
    }
    for value, token in checks.get(name, ()):
        fit(s, value, token)
    if name in ('step-89', 'step-94', 'step-122', 'step-124', 'step-128'):
        assert all('!!' not in value and '/tmp/kobra-ui.log' not in value for _, value in s.labels())


driver = root / 'walk.py'
source = driver.read_text().replace('    return name\n', '    check_step(api, name)\n    return name\n')
ns = {'__file__': str(driver), '__name__': '__main__', 'check_step': check_step}
exec(compile(source, str(driver), 'exec'), ns)
