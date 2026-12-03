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
    s.NET.update(ssid='Maple-Street-Home-5G')
    rail(s, 'home')
    s.wait(1.2)
    rail(s, 'settings')
    s.wait(3)
    s.shot('Settings on a network with a longer name (Maple-Street-Home-5G)')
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


# ====================================================================== round 2 additions (fable-walk3)
BASE.update(j7=140, j8=170, j9r=200, j9b=230, j9w=260, j9k=290, j10=300)
LIGHT = (728, 32)


# ------------------------------------------------------------------ J7 runout recovery, start to finish
def j7(s):
    p = s.printer
    s.wait(13)                      # let the idle screen settle before the print
    printing(p)
    s.wait(3)
    s.shot('A print is running from slot 2 (Black PLA)')
    # the spool runs out: the ACE reports slot 2 empty and the printer pauses itself
    p.set(print_stats={'state': 'paused', 'message': 'Filament ran out on slot 2'},
          mmu={'reason_for_pause': 'Filament runout on slot 2', 'gate_status': [1, 0, 1, 0]})
    s.wait(2.5)
    s.shot('Slot 2 runs out: the printer pauses itself')
    attempt(s, s.tap_text, 'Menu')
    s.wait(2)
    s.shot('Home during the runout pause (what does the printer picture say?)')
    attempt(s, s.tap_text, 'Back to print')
    s.wait(1.5)
    attempt(s, s.tap_text, 'Filament', exact=True, nth=0)
    s.wait(1.8)
    s.shot('Tapped Filament on the paused print: slot 2 is empty')
    attempt(s, s.tap_text, 'Load', exact=True)
    s.wait(1.2)
    s.shot('Tapped Load with the slot still empty')
    # owner pushes a new spool (blue PLA) into slot 2
    p.set(mmu={'gate_status': [1, 1, 1, 0], 'gate_color': ['f5f5f5', '5479e6', 'ef9022', ''],
               'gate_material': ['PETG', 'PLA', 'PLA', '']})
    s.wait(2.5)
    s.shot('Owner pushed a new blue spool into slot 2')
    p.post_delay = {'MMU_LOAD': 9}
    attempt(s, s.tap_text, 'Load', exact=True)
    s.wait(.6)
    p.set(mmu={'action': 'Loading'})
    s.wait(1.4)
    s.shot('Tapped Load: the replacement is feeding')
    attempt(s, s.tap_text, 'Back to print')
    s.wait(1.5)
    s.shot('Went back to the print while the load is still running')
    attempt(s, s.tap_text, 'Resume', exact=True)
    s.wait(1.2)
    s.shot('Tapped Resume while the load is still running')
    attempt(s, s.tap_text, 'Filament', exact=True, nth=0)
    s.wait(7)
    p.set(mmu={'action': 'Idle'})
    s.wait(2.5)
    s.shot('Load finished: what does the Filament screen tell the owner to do next?')
    s.wait(5)
    s.shot('Same screen 5 s later (the "loaded" banner has gone)')
    attempt(s, s.tap_text, 'Back to print')
    s.wait(1.5)
    s.shot('Back on the print screen after the load')
    attempt(s, s.tap_text, 'Resume', exact=True)
    p.set(print_stats={'message': ''}, mmu={'reason_for_pause': ''})
    s.wait(2.5)
    s.shot('Tapped Resume: printing again, now from the blue spool')
    attempt(s, s.tap_text, 'Menu')
    s.wait(2.5)
    s.shot('Home after the swap: slot 2 is Blue now. Does the printer picture agree?')
    rail(s, 'filament')
    s.wait(1.8)
    s.shot('Filament screen while the print runs again')
    # second runout: this time the owner taps the big Resume button first, with the slot still empty
    p.set(print_stats={'state': 'paused', 'message': 'Filament ran out on slot 2'},
          mmu={'reason_for_pause': 'Filament runout on slot 2', 'gate_status': [1, 0, 1, 0]})
    s.wait(2.5)
    attempt(s, s.tap_text, 'Back to print')
    s.wait(1.5)
    s.shot('A second runout. Slot 2 is empty again')
    attempt(s, s.tap_text, 'Resume', exact=True)
    s.wait(1.5)
    s.shot('Tapped Resume straight away, with slot 2 still empty')


# ------------------------------------------------------------------ J8 Start screen: does the colour match?
def pre_j8(p):
    # slot 1 White PETG, slot 2 Black PLA, slot 3 Orange PLA, slot 4 empty (the round-1 starting state)
    pass


PRE['j8'] = pre_j8


def open_file(s, name, page2=False):
    rail(s, 'files')
    s.wait(1.5)
    s.tap(752 if page2 else 680, 96)
    s.wait(1.0)
    ok = attempt(s, s.tap_text, name)
    s.wait(1.8)
    return ok


def j8(s):
    p = s.printer
    s.wait(3)
    open_file(s, 'Bed cable clip', page2=True)
    s.shot('Bed cable clip wants Gray PLA. Loaded: Black PLA (slot 2) and Orange PLA (slot 3). No gray anywhere')
    attempt(s, s.tap_text, 'Slot 3 · Orange PLA')
    s.wait(1.2)
    s.shot('Opened the slot picker for the Gray PLA row')
    attempt(s, s.tap_text, 'Black PLA')
    s.wait(1.2)
    s.shot('Picked slot 2 (Black PLA) instead')
    p.post_delay = {'print/start': 4}
    attempt(s, s.tap_text, 'Start print')
    s.wait(1.2)
    s.shot('Tapped Start print with a different colour: is there any pause for thought?')
    s.wait(5)
    p.set(print_stats={'state': 'standby', 'filename': ''})       # throw that job away
    p.post_delay = {}
    s.wait(3)
    attempt(s, s.tap_text, 'Home', nth=0)
    s.wait(1)
    # a gray PLA spool goes into slot 4: now there is a real match
    p.set(mmu={'gate_status': [1, 1, 1, 1], 'gate_color': ['f5f5f5', '0b0b0b', 'ef9022', '9aa0a6'],
               'gate_material': ['PETG', 'PLA', 'PLA', 'PLA'], 'ttg_map': [0, 1, 2, 3]})
    s.wait(2)
    open_file(s, 'Bed cable clip', page2=True)
    s.shot('A gray PLA spool is now in slot 4: same file again')
    # a near miss: silver instead of gray
    p.set(mmu={'gate_color': ['f5f5f5', '0b0b0b', 'ef9022', 'c9ced6']})
    s.wait(2.5)
    s.shot('Slot 4 swapped for a lighter silver PLA (a near miss)')
    # same colour, wrong material
    p.set(mmu={'gate_color': ['f5f5f5', '0b0b0b', 'ef9022', '949aa2'], 'gate_material': ['PETG', 'PLA', 'PLA', 'PETG'],
               'gate_status': [1, 0, 0, 1]})
    s.wait(2.5)
    s.shot('Only a gray PETG spool is loaded (right colour, wrong material)')
    attempt(s, s.tap_text, 'No slot')
    s.wait(1.2)
    s.shot('Opened the picker: the only spool is the wrong material')
    attempt(s, s.tap_text, 'Gray PETG')
    s.wait(1.2)
    s.shot('Picked the PETG spool for a PLA file anyway')
    attempt(s, s.tap_text, 'Start print')
    s.wait(1.5)
    s.shot('Tapped Start print with the wrong material')
    for word in ('Cancel', 'Back', 'Close'):
        if attempt(s, s.tap_text, word, exact=True):
            break
    s.wait(1)
    p.take_posts()
    p.set(mmu={'gate_status': [1, 1, 1, 0], 'gate_color': ['f5f5f5', '0b0b0b', 'ef9022', ''],
               'gate_material': ['PETG', 'PLA', 'PLA', '']})
    s.wait(2)
    rail(s, 'home')
    s.wait(1)
    open_file(s, 'Blue PETG cover')
    s.shot('Blue PETG file; the only PETG loaded is White')
    rail(s, 'home')
    s.wait(1)
    open_file(s, 'Single-color', page2=True)
    s.shot('Black PLA file with Black PLA loaded (an exact match)')
    rail(s, 'home')
    s.wait(1)
    open_file(s, 'Four-color PLA')
    s.shot('Four-colour PLA file with only two PLA spools loaded')
    rail(s, 'files')
    s.wait(1.5)
    s.shot('Files list: do the chips warn about colour?')


# ------------------------------------------------------------------ J9 Home in every state, one loaded colour per run
def home_states(colour, name, full=True):
    def pre(p):
        p.set(mmu={'gate': 0, 'filament': 'Loaded', 'gate_status': [1, 1, 1, 0],
                   'gate_material': ['PLA', 'PLA', 'PLA', ''], 'gate_color': [colour, '0b0b0b', 'ef9022', '']})

    def run(s):
        p = s.printer
        s.wait(14)
        s.shot('Home, Ready, %s PLA loaded from slot 1, light on' % name)
        s.tap(*LIGHT)
        s.wait(3)
        s.shot('Ready, %s, light off' % name)
        s.tap(*LIGHT)
        s.wait(3)
        # heating: the owner preheats the nozzle from Controls
        p.set(extruder={'temperature': 120, 'target': 220})
        s.wait(3)
        s.shot('Heating (nozzle preheating to 220), %s, light on' % name)
        s.tap(*LIGHT)
        s.wait(3)
        s.shot('Heating, %s, light off' % name)
        if not full:
            p.set(extruder={'temperature': 30, 'target': 0})
            return
        # printing
        printing(p, progress=.42, layer=50, gate=0)
        s.wait(3)
        attempt(s, s.tap_text, 'Menu')
        s.wait(2.5)
        s.shot('Printing 42%%, %s, light off (it was switched off just before the print)' % name)
        s.tap(*LIGHT)
        s.wait(3)
        s.shot('Printing, %s, tapped Light: the pill says on' % name)
        # paused
        p.set(print_stats={'state': 'paused', 'message': 'Paused on the screen'})
        s.wait(3)
        attempt(s, s.tap_text, 'Menu')
        s.wait(2.5)
        s.shot('Paused, %s, light on' % name)
        s.tap(*LIGHT)
        s.wait(3)
        s.shot('Paused, %s, light off' % name)
        s.tap(*LIGHT)
        s.wait(2)
        # error
        p.set(print_stats={'state': 'error', 'message': 'Heater extruder not heating at expected rate'},
              extruder={'target': 0}, heater_bed={'target': 0})
        s.wait(3)
        s.shot('The print fails: the error takes over the whole screen')
        attempt(s, s.tap_text, 'OK', exact=True)
        s.wait(2.5)
        s.shot('Home after acknowledging the error, %s, light on' % name)
        s.tap(*LIGHT)
        s.wait(3)
        s.shot('Home after the error, %s, light off' % name)
        s.tap(*LIGHT)
        s.wait(2)
        # afterwards: unload and see whether the picture lets go of the colour
        p.set(print_stats={'state': 'standby', 'message': '', 'filename': ''}, mmu={'gate': -1, 'filament': 'Unloaded'},
              extruder={'temperature': 40, 'target': 0}, heater_bed={'temperature': 30, 'target': 0})
        s.wait(4)
        s.shot('Filament unloaded 4 s ago (nothing in the nozzle), light on')
        s.wait(14)
        s.shot('Same, 14 s later')

    return pre, run


for _key, _colour, _name, _full in (('j9r', 'e53935', 'Red', True), ('j9b', '0086d6', 'Blue', True),
                                   ('j9w', 'f2f2ee', 'White', True), ('j9k', '0b0b0b', 'Black', False)):
    PRE[_key], globals()[_key] = home_states(_colour, _name, _full)


# ------------------------------------------------------------------ J10 touching the printer picture
def j10(s):
    p = s.printer
    s.wait(14)
    s.shot('Home, Ready, settled')
    s.tap(270, 280)
    s.wait(1.5)
    s.shot('Tapped the printer picture')
    s.drag(200, 300, 330, 300, .8, keep=True)
    s.shot('Finger dragging the picture to the right (still down)')
    s.release(.6)
    s.shot('Let go: the printer has turned')
    s.drag(330, 300, 130, 300, 1.2)
    s.wait(.8)
    s.shot('Dragged the other way, further (looking for the back of the printer)')
    for _ in range(3):
        s.drag(140, 300, 400, 300, .5)
        s.wait(.5)
    s.shot('Several more drags: is the status still readable when the little screen faces away?')
    s.wait(8)
    s.shot('Left alone for 8 s')
    s.wait(6)
    s.shot('Left alone for 14 s')
    # does a sideways brush across the picture ever press something by mistake?
    s.drag(300, 280, 520, 280, .4)
    s.wait(1.5)
    s.shot('A swipe that starts on the picture and ends on the Print button')
    printing(p, progress=.42, layer=50)
    s.wait(3)
    attempt(s, s.tap_text, 'Menu')
    s.wait(2.5)
    s.drag(200, 300, 360, 300, .8)
    s.wait(1.5)
    s.shot('Dragging the picture during a print')


# ------------------------------------------------------------------ J11 holds: delete a file, start with the wrong material
BASE.update(j11=320)


def j11(s):
    p = s.printer
    s.wait(3)
    open_file(s, 'Bed cable clip', page2=True)
    attempt(s, s.tap_text, 'Delete')
    s.wait(1.2)
    s.shot('Tapped Delete briefly')
    s.press_text('Delete', .55)
    s.shot('Holding Delete, about halfway')
    s.release(.2)
    s.wait(1.0)
    s.shot('Let go early')
    attempt(s, s.tap_text, 'Slot 3 · Orange PLA')
    s.wait(1.2)
    attempt(s, s.tap_text, 'White PETG')
    s.wait(1.2)
    s.shot('Chose the White PETG spool for a PLA file')
    for word in ('Start anyway', 'Start print'):
        if attempt(s, s.tap_text, word):
            break
    s.wait(1.5)
    s.shot('Tapped the start button briefly with the wrong material chosen')
    p.post_delay = {'print/start': 3}
    for word in ('Start anyway', 'Start print'):
        try:
            s.hold_text(word, 1.3, settle=.6)
            break
        except LookupError:
            pass
    s.shot('Held the start button for a full second')
    s.wait(5)
    p.set(print_stats={'state': 'standby', 'filename': ''})
    p.post_delay = {}
    s.wait(3)
    attempt(s, s.tap_text, 'Home', nth=0)      # leave the Stopped summary of the thrown-away job
    s.wait(1.5)
    open_file(s, 'Single-color', page2=True)
    s.hold_text('Delete', 1.3, settle=1.5)
    s.shot('Held Delete for a full second on another file')
    rail(s, 'files')
    s.wait(1.5)
    s.shot('Files after the delete')


# ====================================================================== round 3 additions (fable-walk3)
BASE.update(j12=500, j13=540, j9k=580)
PRE['j9k'], j9k = home_states('0b0b0b', 'Black', True)     # black now gets the full run


def count(s, label, want=None):
    """How many Resume commands did the fake printer receive since the last count?"""
    posts = s.printer.take_posts()
    n = sum('/printer/print/resume' in line for line in posts)
    for line in posts:
        s.say('    PRINTER GOT: ' + line)
    s.say('    COUNT %-46s resume commands: %d%s' % (label, n, '' if want is None or want == n else '   !! expected %d' % want))
    return n


def runout(p, slot_present=False):
    p.set(print_stats={'state': 'paused', 'message': 'Filament ran out on slot 2'},
          mmu={'reason_for_pause': 'Filament runout on slot 2', 'gate_status': [1, 1 if slot_present else 0, 1, 0],
               'action': 'Idle', 'gate': 1})


# ------------------------------------------------------------------ J12 Resume after a runout: what reaches the printer?
def j12(s):
    p = s.printer
    s.wait(13)
    printing(p)
    s.wait(3)
    runout(p)
    s.wait(2.5)
    p.take_posts()
    s.shot('Runout pause, slot 2 empty, nothing touched yet')
    attempt(s, s.tap_text, 'Resume', exact=True)
    s.wait(.6)
    count(s, 'A: tap, slot empty', 0)
    s.shot('A: tapped Resume with the slot empty')
    s.wait(4)
    s.shot('A: 4 s later (does the explanation stay?)')
    for _ in range(4):
        attempt(s, s.tap_text, 'Resume', exact=True, settle=.15)
    s.wait(.5)
    count(s, 'B: four quick taps, slot empty', 0)
    RX, RY, _ = s.target('Resume', exact=True)
    s.say('    aim at the Resume button -> (%d, %d)' % (RX, RY))
    s.drag(RX, RY, RX, RY, .6, keep=True)
    s.shot('C: holding Resume, 0.6 s in (finger still down)')
    s.release(.8)
    count(s, 'C: hold released at 0.6 s', 0)
    s.shot('C: let go early')
    s.hold(*s.target('Resume', exact=True)[:2], 1.3, settle=1.5)
    count(s, 'D: full 1.3 s hold, slot empty', 1)
    s.shot('D: held Resume for the full second with the slot empty (owner override)')
    # second runout: the ACE itself reports motion (someone pressed its button)
    printing(p)
    s.wait(2)
    runout(p)
    s.wait(2)
    p.set(mmu={'action': 'Loading'})
    s.wait(1.5)
    p.take_posts()
    s.shot('E: second runout; the ACE reports filament moving by itself')
    attempt(s, s.tap_text, 'Resume', exact=True)
    s.wait(.5)
    n = count(s, 'E: tap while the ACE moves', 0)
    s.hold(*s.target('Resume', exact=True)[:2], 1.4, settle=.8)
    count(s, 'E: full hold while the ACE moves', 0)
    s.shot('E: tapped, then held Resume while the ACE moves')
    p.set(mmu={'action': 'Idle'})
    s.wait(1.5)
    # owner puts a spool in but has not loaded it
    attempt(s, s.tap_text, 'Filament', exact=True, nth=0)
    s.wait(1.5)
    p.set(mmu={'gate_status': [1, 1, 1, 0], 'gate_color': ['f5f5f5', '5479e6', 'ef9022', ''],
               'gate_material': ['PETG', 'PLA', 'PLA', '']})
    s.wait(2.5)
    s.shot('F: new blue spool pushed into slot 2, not loaded yet (Filament screen)')
    attempt(s, s.tap_text, 'Back to print')
    s.wait(1.5)
    p.take_posts()
    s.shot('F: back on the print screen with the spool present but not loaded')
    attempt(s, s.tap_text, 'Resume', exact=True)
    s.wait(.6)
    count(s, 'F: tap, spool present but not loaded', 0)
    s.shot('F: tapped Resume (spool present, not loaded)')
    # load it, and try Resume during the load
    attempt(s, s.tap_text, 'Filament', exact=True, nth=0)
    s.wait(1.5)
    p.post_delay = {'MMU_LOAD': 9}
    attempt(s, s.tap_text, 'Load', exact=True)
    s.wait(.6)
    p.set(mmu={'action': 'Loading'})
    s.wait(1.2)
    attempt(s, s.tap_text, 'Back to print')
    s.wait(1.2)
    posts = [x for x in p.take_posts()]
    for line in posts:
        s.say('    PRINTER GOT: ' + line)
    s.shot('G: load running, back on the print screen')
    attempt(s, s.tap_text, 'Resume', exact=True)
    s.wait(.4)
    count(s, 'G: tap during the load', 0)
    s.hold(*s.target('Resume', exact=True)[:2], 1.4, settle=.6)
    count(s, 'G: full hold during the load', 0)
    s.shot('G: tapped, then held Resume during the load')
    s.wait(6)
    p.set(mmu={'action': 'Idle'})
    s.wait(2.5)
    p.take_posts()
    s.shot('H: load finished (print screen)')
    attempt(s, s.tap_text, 'Resume', exact=True)
    s.wait(.3)
    attempt(s, s.tap_text, 'Resume', exact=True)          # an impatient second tap
    p.set(print_stats={'message': ''}, mmu={'reason_for_pause': ''})
    s.wait(2.5)
    count(s, 'H: normal tap after the load (+1 impatient tap)', 1)
    s.shot('H: tapped Resume after the load: printing again')
    # an ordinary pause must still be a plain tap
    attempt(s, s.tap_text, 'Pause')
    s.wait(2.5)
    p.take_posts()
    s.shot('I: ordinary pause (owner tapped Pause)')
    attempt(s, s.tap_text, 'Resume', exact=True)
    s.wait(2)
    count(s, 'I: tap after an ordinary pause', 1)
    s.shot('I: resumed from an ordinary pause')


# ------------------------------------------------------------------ J13 looking for new problems from the fixes
def pre_j13(p):
    p.light = False
    p.set(mmu={'gate': 2, 'filament': 'Loaded'})          # orange loaded: same hue as the heating colour


PRE['j13'] = pre_j13


def j13(s):
    p = s.printer
    s.wait(2.5)
    s.shot('Home 2.5 s after boot; the lamp was already off; Orange loaded')
    s.wait(12)
    s.shot('Home, settled, lamp off, Orange loaded')
    p.set(heater_bed={'temperature': 31, 'target': 60})
    s.wait(3)
    s.shot('Bed only heating to 60')
    p.set(extruder={'temperature': 180, 'target': 220}, heater_bed={'temperature': 104, 'target': 110})
    s.wait(3)
    s.shot('Nozzle and bed both heating (3-digit bed)')
    rail(s, 'controls')
    s.wait(1.5)
    s.shot('Controls while both heat: heating colour')
    rail(s, 'filament')
    s.wait(1.5)
    s.shot('Filament while the nozzle heats')
    p.set(extruder={'temperature': 30, 'target': 0}, heater_bed={'temperature': 30, 'target': 0})
    s.wait(2)
    attempt(s, s.tap_text, 'Dry 4 h')
    s.wait(4)
    rail(s, 'home')
    s.wait(3)
    s.shot('Home while the dryer runs')
    rail(s, 'filament')
    s.wait(1.2)
    attempt(s, s.tap_text, 'Stop dry')
    s.wait(3)
    rail(s, 'home')
    s.wait(12)
    # turn the model to the back, then a print starts straight away
    for _ in range(3):
        s.drag(140, 300, 400, 300, .5)
        s.wait(.3)
    s.shot('Turned the picture away from the front')
    printing(p, progress=.05, layer=6, duration=200, gate=2)
    s.wait(1.2)
    attempt(s, s.tap_text, 'Menu')
    s.wait(1.0)
    s.shot('A print began right after: Home about 2 s into the print')
    s.wait(4)
    s.shot('Home 6 s into the print: is the picture facing front?')
    s.drag(200, 300, 360, 300, .8)
    s.wait(1.5)
    s.shot('Tried to turn the picture during the print')
    # orange filament printing vs heating orange vs paused amber
    attempt(s, s.tap_text, 'Back to print')
    s.wait(1.5)
    s.shot('Print screen, Orange filament, printing')
    p.set(print_stats={'state': 'paused', 'message': ''})
    s.wait(2.5)
    s.shot('Print screen, paused (amber) with Orange filament')
    attempt(s, s.tap_text, 'Menu')
    s.wait(2.5)
    s.shot('Home, paused, Orange loaded, lamp off')
    # finished print
    p.set(print_stats={'state': 'complete', 'print_duration': 3923, 'info': {'current_layer': 119, 'total_layer': 119}},
          virtual_sdcard={'progress': 1.0}, display_status={'progress': 1.0},
          heater_bed={'temperature': 58, 'target': 0}, extruder={'temperature': 205, 'target': 0})
    s.wait(3)
    s.shot('Print complete')
    rail(s, 'home')
    s.wait(2)
    attempt(s, s.tap_text, 'Home', nth=0)
    s.wait(2.5)
    s.shot('Home after the finished print')
    p.set(print_stats={'state': 'standby', 'filename': ''})
    s.wait(2)
    # model free again after the print?
    s.drag(200, 300, 330, 300, .8)
    s.wait(.6)
    s.shot('After the print: can the picture be turned again?')
    # offline Home
    p.down = True
    s.wait(9)
    s.shot('Printer service stops answering: Home 9 s in')
    p.down = False
    s.wait(9)
    s.shot('Back online')
    # the ACE picture with black + dark navy spools
    p.set(mmu={'gate_status': [1, 1, 1, 1], 'gate_color': ['0b0b0b', '10204a', 'ef9022', '1a1a1a'],
               'gate_material': ['PLA', 'PLA', 'PLA', 'PETG'], 'gate': 0, 'filament': 'Loaded'})
    rail(s, 'filament')
    s.wait(3)
    s.shot('ACE picture: Black, dark navy, Orange, near-black')
    attempt(s, s.tap_text, 'Slot 4')
    s.wait(1.5)
    s.shot('Same, slot 4 selected')
    rail(s, 'home')
    s.wait(12)
    s.shot('Home with Black loaded and three dark spools')


# ------------------------------------------------------------------ J14 Home wording through a whole load
BASE.update(j14=600)


def j14(s):
    p = s.printer
    s.wait(2.5)
    rail(s, 'filament')
    s.wait(1.5)
    attempt(s, s.tap_text, 'Slot 3 · Orange')
    s.wait(1)
    p.post_delay = {'MMU_LOAD': 14}
    attempt(s, s.tap_text, 'Load', exact=True)
    s.wait(.5)
    p.set(extruder={'temperature': 96, 'target': 220}, mmu={'action': 'Heating'})
    rail(s, 'home')
    s.wait(2.5)
    s.shot('Home during a load: nozzle heating')
    p.set(extruder={'temperature': 221, 'target': 220}, mmu={'action': 'Loading'})
    s.wait(3)
    s.shot('Home during a load: nozzle hot, filament feeding')
    p.set(mmu={'action': 'Idle'})
    s.wait(10)
    p.set(extruder={'temperature': 214, 'target': 0})
    s.wait(2)
    s.shot('Home after the load')
