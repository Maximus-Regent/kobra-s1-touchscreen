"""Exercise the actual App deadline methods with a virtual monotonic clock."""
import ast
import math
from pathlib import Path
import sys
from types import SimpleNamespace


def main(path):
    tree = ast.parse(path.read_text())
    app_class = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'App')
    methods = [node for node in app_class.body if isinstance(node, ast.FunctionDef)
               and node.name in ('tick', 'update_due', 'next_update')]
    clock = SimpleNamespace(now=100.0)
    clock.monotonic = lambda: clock.now
    clock.time = lambda: 3000 + clock.now - 100
    views = {'offline': ('offline', None)}
    browse = {name: ('browse', name) for name in ('home', 'controls', 'filament')}
    scope = dict(time=clock, math=math, VIEWS=views, BROWSE_VIEWS=browse, DIM_AFTER=180,
                 BANNER_SECONDS=6, _thumb_cache=SimpleNamespace(resume_ready=lambda: None))
    exec(compile(ast.Module(body=methods, type_ignores=[]), str(path), 'exec'), scope)

    home = SimpleNamespace(wake_deadline=lambda: 106.0)
    key = browse['home']
    state = SimpleNamespace(current=home, view=key, screens={key: home}, _state={},
                            st=lambda: {}, touching=lambda: False, modal_open=lambda: False,
                            dimmed=False, _wake_pending=False, pending=None, last_touch=100.0,
                            display_pipeline=None, toast_key=None, retry_at=0, frame_pending=None,
                            prebuild_views=[], last_k3=100.0,
                            files_thumbs=SimpleNamespace(pump=lambda: None, retry_deadline=lambda: math.inf))
    fired = []

    def update_screen(now):
        if now >= state.last_k3 + 5:
            state.last_k3 = now
        if home.wake_deadline is not None and now >= home.wake_deadline():
            fired.append(now)
            home.wake_deadline = None

    state.update_screen = update_screen

    def measured_tick():
        assert scope['tick'](state) is None

    state.tick = measured_tick
    state.next_update = lambda now: scope['next_update'](state, now)
    periods = []
    timer = SimpleNamespace(set_period=periods.append, reset=lambda: None)
    for now in (100.0, 105.0, 106.0):
        clock.now = now
        scope['update_due'](state, timer)
    assert periods == [5000, 1000, 4000], periods
    assert fired == [106.0], fired

    state._state = {}
    home.wake_deadline = lambda: 107.0
    assert state.next_update(106.0) == 107.0
    for field in ('dimmed', '_wake_pending'):
        setattr(state, field, True)
        assert state.next_update(106.0) == 110.0, field
        setattr(state, field, False)
    for field in ('touching', 'modal_open'):
        setattr(state, field, lambda: True)
        assert state.next_update(106.0) == 110.0, field
        setattr(state, field, lambda: False)
    state.current = SimpleNamespace(wake_deadline=lambda: 108.0)
    assert state.next_update(106.0) == 110.0
    state.current = home
    home.wake_deadline = lambda: 105.0
    assert state.next_update(106.0) == 110.0
    print('PASS view deadline at 6 s, no polling, quiet when blocked or expired')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
