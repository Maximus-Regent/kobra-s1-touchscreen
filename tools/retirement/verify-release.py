"""Exercise the frozen release archive with the reviewed R3 host fixtures."""
import ast
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import TestCase
from unittest.mock import Mock, patch


def prepare_rehearsal(reviewed, destination):
    source = reviewed.read_text()
    updates = {
        '    log = SimpleNamespace(exception=rejected)':
            '    log = SimpleNamespace(exception=rejected)\n    home_events = []',
        "'BROWSE_VIEWS': {'home': 'home'}, 'startup_event': lambda event: None,":
            "'BROWSE_VIEWS': {'home': 'home'}, 'startup_event': home_events.append,",
        '    fixture.startup_frame = lambda event: methods.startup_frame(fixture, event)':
            '    fixture.request_update = noop\n'
            '    fixture.rail_slide_active = lambda: False\n'
            '    fixture.rail_target = None\n'
            '    fixture.startup_frame = lambda event: methods.startup_frame(fixture, event)',
        '    methods.run(fixture)':
            "    methods.run(fixture)\n    assert home_events.count('home rendered') == 1",
        'promoted L17 recovery': 'promoted release recovery',
    }
    for old, new in updates.items():
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    destination.write_text(source)


def verify_deploy_markers(app):
    sys.path.insert(0, str(app))
    import queued_pointer as pointer

    module = ast.parse((app / 'main.py').read_text())
    event = next(node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == 'startup_event')
    clock = Mock()
    clock.monotonic.return_value = 12.0
    namespace = {'time': clock, 'log': pointer.log}
    exec(compile(ast.Module(body=[event], type_ignores=[]), str(app / 'main.py'), 'exec'), namespace)
    logs = TestCase()
    with logs.assertLogs('ui', 'INFO') as captured:
        namespace['startup_event']('home rendered')
    assert captured.output == ['INFO:ui:[startup uptime=12.000] home rendered']

    lv = Mock()
    lv.ffi.callback.return_value = lambda handler: handler
    with (patch.object(pointer.os, 'open', return_value=7), patch.object(pointer.os, 'close'),
          patch.object(pointer.fcntl, 'ioctl') as ioctl, logs.assertLogs('ui', 'INFO') as captured):
        instance = pointer.QueuedPointer(lv, Mock(), 800, 480, Mock())
        ioctl.assert_called_with(7, pointer.EVIOCGRAB, 1)
        instance.close()
    assert captured.output == [f'INFO:ui:touch grabbed pid={pointer.os.getpid()}']
    print('Deploy health markers: Home startup event and exclusive touch grab PID emitted')


def verify_backlight_class(app):
    sys.path.insert(0, str(app))
    import kms_restore
    import stock_ui

    assert stock_ui.BACKLIGHT == Path('/sys/class/backlight/backlight')
    assert Path(kms_restore.BACKLIGHT) == stock_ui.BACKLIGHT / 'brightness'
    with tempfile.TemporaryDirectory(prefix='stockload-release-backlight-') as temp:
        backlight = Path(temp)
        for name, value in {'brightness': '70', 'actual_brightness': '70',
                            'max_brightness': '255', 'bl_power': '4'}.items():
            (backlight / name).write_text(value)
        writes = []
        write_text = Path.write_text

        def record_write(path, data, *args, **kwargs):
            writes.append((path, data))
            result = write_text(path, data, *args, **kwargs)
            if path == backlight / 'brightness':
                write_text(backlight / 'actual_brightness', data)
            return result

        with patch.object(stock_ui, 'BACKLIGHT', backlight), patch.object(Path, 'write_text', record_write):
            assert stock_ui.main(['panel-light']) == 0
            assert stock_ui.main(['panel-light']) == 0
        assert writes == [(backlight / 'brightness', '255\n'), (backlight / 'bl_power', '0\n')]
    print('Backlight init writes only kernel class brightness and bl_power, idempotently')


if __name__ == '__main__':
    reviewed, destination, app, recovery = map(Path, sys.argv[1:])
    fixture = destination / 'verify.py'
    prepare_rehearsal(reviewed, fixture)
    subprocess.run([sys.executable, '-B', str(fixture), str(app), str(recovery)], check=True)
    verify_deploy_markers(app)
    verify_backlight_class(app)
