# This scenario is appended to the LVGL host renderer by test-ui-host.sh.
from pathlib import Path

from hero3d import loaded_filament_color


def wait_for(check, reason):
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        if check():
            return
        pump(.05)
    raise AssertionError(reason)


def current_colour():
    return loaded_filament_color(app.st().get('mmu'), moon.parse_hex)


def set_mmu(**fields):
    config = Path(os.environ['KOBRA_FAKE_CONFIG'])
    pending = config.with_suffix('.next')
    pending.write_text(json.dumps({
        'live_print': True,
        'status': {'print_stats': {'state': 'standby'}, 'mmu': fields},
    }))
    pending.replace(config)


home_view, files_view = ('browse', 'home'), ('browse', 'files')
wait_for(lambda: app.view == home_view and current_colour() == 0x5479E6, 'Home missed the loaded colour')
home = app.screens[home_view]
home_colours = [current_colour()]


def refresh_hero_colour():
    colour = current_colour()
    if colour == home_colours[-1]:
        return False
    home_colours.append(colour)
    return True


home.parts.append(refresh_hero_colour)
app.nav('files')
wait_for(lambda: app.view == files_view and 'ttg_map' in app.moon.state.get('mmu', {}),
         'Files subscription did not become active')
set_mmu(filament='unloaded', gate=0)
wait_for(lambda: home_colours[-1] is None, 'Hidden Home missed the unloaded state')
assert app.view == files_view
set_mmu(filament='loaded', gate=1, gate_status=[0, 1, 1, 0],
        gate_color=['5479e6', 'ed423d', 'f5f5f5', '343434'])
wait_for(lambda: home_colours[-1] == 0xED423D, 'Hidden Home missed the new loaded colour')
assert app.view == files_view and app.screens[home_view] is home
app.nav('home')
wait_for(lambda: app.view == home_view, 'Could not return to Home')
assert app.current is home and home_colours == [0x5479E6, None, 0xED423D]
app.nav('filament')
wait_for(lambda: app.view == ('browse', 'filament') and 'mmu_machine' in app.moon.state
         and current_colour() == 0xED423D, 'Filament missed the new loaded colour')
print('Fake :7199 updated retained Home while Files stayed active and carried the new colour to Filament')
