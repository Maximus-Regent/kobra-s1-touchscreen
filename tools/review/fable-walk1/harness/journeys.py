"""The six owner journeys. Each runs in a fresh app process (a fresh boot)."""
BASE = {'probe': 900, 'j1': 5, 'j2': 10, 'j3': 45, 'j4': 75, 'j5': 95, 'j6': 110}
PRE = {}
RAIL = {'home': 44, 'filament': 124, 'files': 204, 'controls': 284, 'settings': 364}


def rail(s, name):
    s.tap(52, RAIL[name])


def probe(s):
    s.wait(2.5)
    s.shot('home after boot')
    for name in ('filament', 'files', 'controls', 'settings'):
        rail(s, name)
        s.wait(1.5)
        s.shot(name)


def attempt(s, fn, *a, **k):
    try:
        fn(*a, **k)
        return True
    except LookupError as e:
        s.say('    !! ' + str(e)[:300])
        return False


RAIL.update(home=44, filament=124, files=204, controls=284, settings=432)


# ------------------------------------------------------------------ J1 first boot
def pre_j1(p):
    p.down = True


PRE['j1'] = pre_j1


def j1(s):
    p = s.printer
    s.wait(.3)
    s.shot('App takes over from the boot player; the printer software (Moonraker) is not answering yet')
    s.wait(3.5)
    s.shot('3.8 s later, still no answer')
    p.set(webhooks={'state': 'startup', 'state_message': 'Printer is not ready'})
    p.down = False
    s.wait(4)
    s.shot('Moonraker is up, Klipper still starting')
    p.set(webhooks={'state': 'ready', 'state_message': 'Printer is ready'})
    s.wait(2.5)
    s.shot('Printer ready: Home')
    s.wait(4)
    s.shot('Home, a few seconds later (settled)')


# ------------------------------------------------------------------ J2 start a print
def j2(s):
    p = s.printer
    s.wait(2.5)
    s.shot('Home, idle. Owner wants to print something')
    rail(s, 'files')
    s.wait(1.5)
    s.shot('Files')
    s.tap(752, 96)
    s.wait(1.2)
    s.shot('Files page 2 (tapped the right arrow)')
    s.tap(680, 96)
    s.wait(1.0)
    attempt(s, s.tap_text, 'Newest')
    s.wait(1.0)
    s.shot('Tapped the sort button')
    attempt(s, s.tap_text, 'A to Z')
    s.wait(1.0)
    # a file that cannot print with what is loaded
    attempt(s, s.tap_text, 'White ABS flex test')
    s.wait(1.5)
    s.shot('Opened the ABS file (no ABS loaded)')
    s.tap(176, 32)
    s.wait(1.2)
    s.shot('Tapped the title/back area at top-left of the details screen')
    attempt(s, s.tap_text, 'Base plinth (top')
    s.wait(1.8)
    s.shot('Opened Base plinth: details / Start screen')
    attempt(s, s.tap_text, 'Slot 3')
    s.wait(1.2)
    s.shot('Tapped the second filament row (file wants Gray PLA; slot 3 actually holds Orange PLA)')
    attempt(s, s.tap_text, 'Close')
    s.wait(1.0)
    p.post_delay = {'print/start': 5}
    attempt(s, s.tap_text, 'Start print')
    s.wait(.3)
    s.shot('Tapped Start print (single tap). 1 s later, printer has not answered yet')
    p.set(heater_bed={'temperature': 41, 'target': 60}, extruder={'temperature': 23, 'target': 0})
    s.wait(3)
    s.shot('Still waiting for the printer to accept the job; bed began heating')
    s.wait(4)
    p.set(heater_bed={'temperature': 52, 'target': 60}, extruder={'temperature': 140, 'target': 220},
          mmu={'gate': 1, 'filament': 'Loaded'})
    s.wait(2)
    s.shot('Printer accepted: print screen while heating')
    p.set(heater_bed={'temperature': 60, 'target': 60}, extruder={'temperature': 220, 'target': 220},
          print_stats={'print_duration': 45}, display_status={'message': 'Bed leveling'})
    s.wait(2)
    s.shot('At temperature, leveling')
    p.set(print_stats={'print_duration': 1500, 'info': {'current_layer': 48, 'total_layer': 119}},
          virtual_sdcard={'progress': .38}, display_status={'progress': .38, 'message': ''})
    s.wait(2.5)
    s.shot('Printing, 38%')
    # pause
    p.post_delay = {'print/pause': 3}
    attempt(s, s.tap_text, 'Pause')
    s.wait(.4)
    s.shot('Tapped Pause; printer still finishing its move')
    s.wait(4)
    s.shot('Paused')
    p.post_delay = {}
    attempt(s, s.tap_text, 'Resume')
    s.wait(2)
    s.shot('Tapped Resume')
    # tune
    attempt(s, s.tap_text, 'Tune')
    s.wait(1.2)
    s.shot('Tapped Tune')
    attempt(s, s.tap_text, '125%')
    s.wait(2)
    s.shot('Chose 125%')
    attempt(s, s.tap_text, 'Tune')
    s.wait(1.0)
    s.tap(760, 60)
    s.wait(1.0)
    s.shot('Reopened Tune, then tapped outside the dialog')
    # leave to Home and look around while printing
    attempt(s, s.tap_text, 'Menu')
    s.wait(1.8)
    s.shot('Tapped Menu: Home while printing')
    rail(s, 'files')
    s.wait(1.5)
    attempt(s, s.tap_text, 'Bed cable clip')
    s.tap(752, 96)
    s.wait(1.0)
    attempt(s, s.tap_text, 'Bed cable clip')
    s.wait(1.5)
    s.shot('Files > another file while a print is running')
    rail(s, 'controls')
    s.wait(1.5)
    s.shot('Controls while printing')
    attempt(s, s.tap_text, 'Move', exact=True)
    s.wait(1.2)
    s.shot('Controls > Move while printing')
    rail(s, 'settings')
    s.wait(1.5)
    s.shot('Settings while printing')
    rail(s, 'home')
    s.wait(1.5)
    attempt(s, s.tap_text, 'Back to print')
    s.wait(1.5)
    s.shot('Home > Back to print')
    # stop: first a plain tap (what a first-timer does), then the hold
    attempt(s, s.tap_text, 'Stop')
    s.wait(1.0)
    s.shot('Tapped Stop briefly (a first-timer will tap, not hold)')
    s.press_text('Stop', .55)
    s.shot('Holding Stop, about halfway')
    s.release(.2)
    s.wait(1.0)
    s.shot('Let go early: did anything happen?')
    p.post_delay = {'print/cancel': 3}
    s.hold_text('Stop', 1.25, settle=.4)
    s.shot('Held Stop for the full second')
    s.wait(4.5)
    s.shot('Printer stopped the job')
    attempt(s, s.tap_text, 'Home', nth=0)
    s.wait(1.5)
    s.shot('Tapped Home on the Stopped screen')


FILE = 'Base plinth (top face down).gcode'


def printing(p, state='printing', progress=.38, layer=48, duration=1500, message='', gate=1):
    p.set(print_stats={'state': state, 'filename': FILE, 'print_duration': duration, 'message': message,
                       'info': {'current_layer': layer, 'total_layer': 119}},
          virtual_sdcard={'progress': progress}, display_status={'progress': progress, 'message': ''},
          heater_bed={'temperature': 60, 'target': 60}, extruder={'temperature': 220, 'target': 220},
          mmu={'gate': gate, 'filament': 'Loaded'})


# ------------------------------------------------------------------ J3 filament
def j3(s):
    p = s.printer
    s.wait(2.5)
    rail(s, 'filament')
    s.wait(1.8)
    s.shot('Filament screen, nothing loaded in the toolhead')
    attempt(s, s.tap_text, 'Slot 3 · Orange')
    s.wait(1.2)
    s.shot('Tapped slot 3 (Orange PLA)')
    p.post_delay = {'MMU_LOAD': 15}
    attempt(s, s.tap_text, 'Load', exact=True)
    s.wait(.5)
    p.set(extruder={'temperature': 96, 'target': 220}, mmu={'action': 'Heating'})
    s.wait(1.5)
    s.shot('Tapped Load (single tap): nozzle heating')
    rail(s, 'home')
    s.wait(1.5)
    s.shot('Went Home in the middle of the load')
    rail(s, 'filament')
    p.set(extruder={'temperature': 221, 'target': 220}, mmu={'action': 'Loading'})
    s.wait(2.5)
    s.shot('Back on Filament: nozzle hot, filament feeding')
    p.set(mmu={'action': 'Idle'})
    s.wait(9)
    p.set(extruder={'temperature': 214, 'target': 0})
    s.wait(1.5)
    s.shot('Load finished')
    rail(s, 'home')
    s.wait(2.0)
    s.shot('Home right after the load: is the orange filament on the printer?')
    s.wait(10)
    s.shot('Home 10 s later')
    # which slot does Home say is loaded; tap the loaded slot tile on Home
    attempt(s, s.tap_text, 'Orange')
    s.wait(1.5)
    s.shot('Tapped the Orange slot tile on Home')
    # switch to another slot while one is loaded
    rail(s, 'filament')
    s.wait(1.2)
    attempt(s, s.tap_text, 'Slot 2 · Black')
    s.wait(1.2)
    s.shot('Slot 3 is in the toolhead; selected slot 2')
    attempt(s, s.tap_text, 'Slot 4')
    s.wait(1.2)
    s.shot('Selected the empty slot 4')
    attempt(s, s.tap_text, 'Load', exact=True)
    s.wait(1.2)
    s.shot('Tapped Load with the empty slot selected')
    # unload
    attempt(s, s.tap_text, 'Slot 3 · Orange')
    s.wait(1.0)
    p.post_delay = {'MMU_UNLOAD': 6}
    attempt(s, s.tap_text, 'Unload', exact=True)
    s.wait(.5)
    p.set(extruder={'temperature': 180, 'target': 220}, mmu={'action': 'Unloading'})
    s.wait(1.5)
    s.shot('Tapped Unload (single tap)')
    s.wait(6.5)
    p.set(extruder={'temperature': 200, 'target': 0}, mmu={'action': 'Idle'})
    s.wait(1.5)
    s.shot('Unload finished')
    rail(s, 'home')
    s.wait(4)
    s.shot('Home after unloading')
    # a load that fails: the ACE reports success but nothing reaches the toolhead
    rail(s, 'filament')
    s.wait(1.2)
    attempt(s, s.tap_text, 'Slot 2 · Black')
    s.wait(.8)
    p.post_delay = {'MMU_LOAD': 3}
    p.react = False
    attempt(s, s.tap_text, 'Load', exact=True)
    s.wait(5.5)
    s.shot('A load that fails (filament never reaches the toolhead)')
    p.react = True
    attempt(s, s.tap_text, 'OK', exact=True)
    s.wait(1.0)
    # dryer
    p.post_delay = {}
    attempt(s, s.tap_text, 'Dry 4 h')
    s.wait(5.5)
    s.shot('Tapped Dry 4 h (single tap)')
    attempt(s, s.tap_text, 'Stop dry')
    s.wait(5)
    s.shot('Tapped the dryer button again')
    # ---- runout during a print
    printing(p)
    s.wait(2.5)
    s.shot('A print is running from slot 2 (Black PLA)')
    p.set(print_stats={'state': 'paused', 'message': 'Filament ran out on slot 2. Load a new spool into the ACE, then tap Resume.'},
          mmu={'reason_for_pause': 'Filament runout on slot 2', 'gate_status': [1, 0, 1, 0]})
    s.wait(2.5)
    s.shot('The spool in slot 2 runs out: printer pauses itself')
    attempt(s, s.tap_text, 'Filament', exact=True, nth=0)
    s.wait(1.8)
    s.shot('Tapped the Filament button on the paused print')
    attempt(s, s.tap_text, 'Slot 2')
    s.wait(1.2)
    s.shot('Selected the slot that ran out')
    # owner puts a new spool in slot 2
    p.set(mmu={'gate_status': [1, 1, 1, 0], 'gate_color': ['f5f5f5', '5479e6', 'ef9022', ''], 'gate_material': ['PETG', 'PLA', 'PLA', '']})
    s.wait(2.5)
    s.shot('Owner pushed a new (blue) spool into slot 2')
    attempt(s, s.tap_text, 'Load', exact=True)
    s.wait(1.5)
    s.shot('Tapped Load during the paused print')
    attempt(s, s.tap_text, 'Back to print')
    rail(s, 'home')
    s.wait(1.5)
    s.shot('Home during the runout pause')
    attempt(s, s.tap_text, 'Back to print')
    s.wait(1.5)
    attempt(s, s.tap_text, 'Resume', exact=True)
    p.set(print_stats={'message': ''}, mmu={'reason_for_pause': ''})
    s.wait(2.5)
    s.shot('Tapped Resume after replacing the spool')


# ------------------------------------------------------------------ J4 controls
def j4(s):
    p = s.printer
    s.wait(2.5)
    rail(s, 'controls')
    s.wait(1.5)
    s.shot('Controls > Temperature, everything cold')
    attempt(s, s.tap_text, 'PLA 220')
    s.wait(1.5)
    p.set(extruder={'temperature': 87})
    s.wait(1.5)
    s.shot('Tapped the PLA 220 preset for the nozzle')
    s.tap(737 + 8, 165)
    s.wait(.6)
    s.tap(737 + 8, 165)
    s.wait(1.5)
    s.shot('Tapped + twice')
    s.tap(369 + 8, 165)
    s.wait(1.5)
    s.shot('Tapped - once')
    attempt(s, s.tap_text, 'PLA 60')
    p.set(extruder={'temperature': 221})
    s.wait(2)
    s.shot('Tapped the bed PLA 60 preset; nozzle reached target')
    s.tap(414, 247)
    s.wait(1.5)
    s.shot('Tapped the nozzle Off preset')
    s.tap(414, 423)
    s.wait(1.5)
    p.set(extruder={'temperature': 180}, heater_bed={'temperature': 38})
    s.wait(1.5)
    s.shot('Tapped the bed Off preset: both cooling')
    # ---- move
    attempt(s, s.tap_text, 'Move', exact=True)
    s.wait(1.5)
    s.shot('Controls > Move, printer not homed')
    attempt(s, s.tap_text, '+10', nth=0)
    s.wait(1.5)
    s.shot('Tapped X +10 while not homed')
    p.post_delay = {'G28': 5}
    attempt(s, s.tap_text, 'Home all')
    s.wait(1.5)
    s.shot('Tapped Home all: homing in progress')
    attempt(s, s.tap_text, '+10', nth=0)
    s.wait(1.0)
    s.shot('Tapped X +10 while it is still homing')
    s.wait(5)
    s.shot('Homing finished')
    attempt(s, s.tap_text, '+10', nth=0)
    s.wait(1.2)
    attempt(s, s.tap_text, '−1', nth=1)
    s.wait(1.2)
    attempt(s, s.tap_text, '+10', nth=2)
    s.wait(1.5)
    s.shot('Jogged X +10, Y -1, Z +10')
    p.post_error = '!! Move out of range: 260.000 150.000 10.000 [0.000]'
    attempt(s, s.tap_text, '+10', nth=0)
    s.wait(2.5)
    s.shot('A jog the printer refuses (already at the end of travel)')
    p.post_error = None
    attempt(s, s.tap_text, 'OK', exact=True)
    s.wait(1.0)
    attempt(s, s.tap_text, 'Motors off')
    s.wait(2.5)
    s.shot('Tapped Motors off')
    # ---- light
    s.tap(728, 32)
    s.wait(1.5)
    s.shot('Tapped Light (top right)')
    rail(s, 'home')
    s.wait(3)
    s.shot('Home with the light off')
    s.tap(728, 32)
    s.wait(3)
    s.shot('Tapped Light again')
    p.post_error = 'Device chamber_light not found'
    s.tap(728, 32)
    s.wait(3)
    s.shot('Light switch that fails')
    p.post_error = None


# ------------------------------------------------------------------ J5 settings
def j5(s):
    p = s.printer
    s.wait(2.5)
    rail(s, 'settings')
    s.wait(4)
    s.shot('Settings')
    attempt(s, s.tap_text, 'Wi-Fi')
    s.wait(1.2)
    attempt(s, s.tap_text, 'Kobra S1 Combo')
    s.wait(1.2)
    s.shot('Tapped the Wi-Fi card, then the Kobra S1 Combo card')
    attempt(s, s.tap_text, 'Reboot')
    s.wait(1.2)
    s.shot('Tapped Reboot briefly')
    attempt(s, s.tap_text, 'Restart screen')
    s.wait(1.2)
    s.shot('Tapped Restart screen (single tap)')
    s.press_text('Stock screen', .5, nth=1)
    s.shot('Holding Stock screen, halfway')
    s.release(.2)
    s.hold_text('Stock screen', 1.25, nth=1)
    s.shot('Held Stock screen for a full second')
    s.hold_text('Reboot', 1.25)
    s.shot('Held Reboot for a full second')
    # a home network with an ordinary, longer name
    s.NET.update(ssid='Garden-Family-5G')
    rail(s, 'home')
    s.wait(1.2)
    rail(s, 'settings')
    s.wait(3)
    s.shot('Settings on a network with a longer name (Garden-Family-5G)')
    # Wi-Fi drops: the screen only talks to the printer locally, so it keeps working
    s.NET.clear()
    rail(s, 'home')
    s.wait(1.2)
    rail(s, 'settings')
    s.wait(3)
    s.shot('Settings with Wi-Fi disconnected')
    rail(s, 'home')
    s.wait(1.5)
    s.shot('Home with Wi-Fi disconnected')


# ------------------------------------------------------------------ J6 failures
def j6(s):
    p = s.printer
    app = s.app
    s.wait(2.5)
    # ---- offline while idle
    p.down = True
    s.wait(1.5)
    s.shot('Idle on Home; the printer software stops answering (1.5 s in)')
    rail(s, 'files')
    s.wait(1.0)
    s.shot('Tried to open Files during the first seconds of the outage')
    s.wait(6)
    s.shot('8 s into the outage')
    s.tap(400, 240)
    s.wait(1)
    app.moon.offline_since -= 45
    s.wait(1.5)
    s.shot('Outage has lasted over 45 s')
    attempt(s, s.tap_text, 'Reboot')
    s.wait(1)
    s.shot('Tapped Reboot briefly on the offline screen')
    p.down = False
    s.wait(9)
    s.shot('Printer software answers again')
    # ---- offline during a print
    printing(p)
    s.wait(2.5)
    p.down = True
    s.wait(8)
    s.shot('Outage in the middle of a print (8 s in)')
    app.moon.offline_since -= 45
    s.wait(1.5)
    s.shot('Outage during a print, over 45 s (1.5 s after the 45 s mark, screen not touched)')
    s.wait(12)
    s.shot('Same outage, 12 s later, still not touched')
    s.tap(240, 300)
    s.wait(1.5)
    s.shot('Touched the screen once')
    printing(p, progress=.41, layer=51, duration=1700)
    p.down = False
    s.wait(9)
    s.shot('Connection back: print was running the whole time')
    # ---- print error
    p.set(print_stats={'state': 'error', 'message': 'Heater extruder not heating at expected rate'},
          extruder={'target': 0}, heater_bed={'target': 0})
    s.wait(2.5)
    s.shot('The print fails with a heater error')
    attempt(s, s.tap_text, 'OK', exact=True)
    s.wait(1.5)
    s.shot('Tapped OK on the error')
    # ---- firmware shutdown
    p.set(webhooks={'state': 'shutdown', 'state_message': 'MCU shutdown: ADC out of range\nOnce the underlying issue is corrected, use the\n"FIRMWARE_RESTART" command to reset the firmware.'})
    s.wait(2.5)
    s.shot('The printer controller shuts itself down')
    attempt(s, s.tap_text, 'Restart firmware')
    s.wait(1.5)
    s.shot('Tapped Restart firmware')
    p.set(webhooks={'state': 'startup', 'state_message': 'Printer is not ready'}, print_stats={'state': 'standby', 'message': ''})
    s.wait(2.5)
    s.shot('Firmware restarting')
    p.set(webhooks={'state': 'ready', 'state_message': 'Printer is ready'})
    s.wait(2.5)
    s.shot('Firmware back')
    # ---- a start the printer rejects
    rail(s, 'home')
    s.wait(1)
    attempt(s, s.tap_text, 'Print', exact=True)
    s.wait(1.5)
    p.post_error = 'Error while trying to print: the printer is busy (another job is being prepared)'
    attempt(s, s.tap_text, 'Start print')
    s.wait(3)
    s.shot('Start print that the printer rejects')
    p.post_error = None
    attempt(s, s.tap_text, 'OK', exact=True)
    s.wait(1.2)
    s.shot('Dismissed the start error')
    # ---- finish a print
    printing(p, progress=.97, layer=116, duration=3800)
    s.wait(2.5)
    s.shot('A print at 97%')
    p.set(print_stats={'state': 'complete', 'print_duration': 3923, 'info': {'current_layer': 119, 'total_layer': 119}},
          virtual_sdcard={'progress': 1.0}, display_status={'progress': 1.0},
          heater_bed={'temperature': 58, 'target': 0}, extruder={'temperature': 205, 'target': 0})
    s.wait(3)
    s.shot('The print completes')
    p.set(heater_bed={'temperature': 34}, extruder={'temperature': 61})
    s.wait(2.5)
    s.shot('Bed has cooled')
    attempt(s, s.tap_text, 'Print again')
    s.wait(1.8)
    s.shot('Tapped Print again')
    rail(s, 'home')
    s.wait(1.5)
    s.shot('Home after a finished print')
