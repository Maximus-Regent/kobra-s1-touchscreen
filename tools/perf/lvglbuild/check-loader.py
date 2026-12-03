"""Check fallback selection without opening the panel or touching firmware."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent / 'integ-candidate'
NAME = 'lvgl-arm-linux-uclibc.so'
MOCK_STOCK = f'''
import os
_library_path = os.path.join(os.getcwd(), {NAME!r})
if not os.path.exists(_library_path) or os.path.exists('force-missing'):
    raise Exception('Unable to find library')
'''
SO = b'the tested tuned library'


def loader_checks(directory):
    root = Path(directory)
    stock = root / 'firmware' / 'lvgl'
    tune = root / 'app' / 'artifacts/tuned'
    stock.mkdir(parents=True)
    tune.mkdir(parents=True)
    binding, binary = stock / '__init__.py', tune / NAME
    binding.write_text(MOCK_STOCK)
    binary.write_bytes(SO)
    (stock / NAME).touch()
    (root / NAME).touch()  # A stray cwd library must never win stock selection.

    source = (ROOT / 'lvgl_loader.py').read_text()
    fixtures = dict(_STOCK_PACKAGE=str(stock),
                    _STOCK_BINDING_SHA256=hashlib.sha256(binding.read_bytes()).hexdigest(),
                    _TUNED_SHA256=hashlib.sha256(SO).hexdigest())
    for key, value in fixtures.items():
        source, replaced = re.subn(rf'^{key} = .*$', f'{key} = {value!r}', source, flags=re.M)
        assert replaced == 1
    source += '''
import json
import logging
logging.basicConfig(level=logging.INFO)
log_selection(logging.getLogger('test'))
print(json.dumps([lv._library_path, os.getcwd(), _fallback_reason]))
'''
    load = tune.parents[1] / 'lvgl_loader.py'
    load.write_text(source)

    def run(name, expected, reason=None, **env):
        child = subprocess.run([sys.executable, '-B', str(load)], cwd=root, check=True,
                               env={**os.environ, 'KOBRA_LVGL_TUNED': '0', 'KOBRA_LVGL_STOCK': '0', **env},
                               text=True, capture_output=True)
        lib, cwd, fallback = json.loads(child.stdout)
        assert Path(lib) == expected / NAME and cwd == str(root), child
        assert f'LVGL library {lib}' in child.stderr, child
        if reason:
            assert reason in fallback and f'Using stock LVGL: {fallback}' in child.stderr, child
        else:
            assert fallback is None, child
        print(name)

    opt_in = dict(KOBRA_LVGL_TUNED='1')
    run('Default stock', stock)
    run('Verified tuned in explicit opt-in', tune, **opt_in)
    run('Environment override', stock, 'KOBRA_LVGL_STOCK=1', KOBRA_LVGL_STOCK='1', **opt_in)
    marker = load.with_name('.lvgl-stock')
    marker.touch()
    run('Crash marker', stock, '.lvgl-stock', **opt_in)
    marker.unlink()
    binary.unlink()
    run('Missing binary', stock, 'FileNotFoundError', **opt_in)
    binary.write_bytes(b'partial library copy')
    run('Wrong ELF digest', stock, f'SHA-256 mismatch for {binary}', **opt_in)
    binary.write_bytes(SO)
    binding.write_text(MOCK_STOCK + '\n')
    run('Wrong stock binding digest', stock, f'SHA-256 mismatch for {binding}', **opt_in)
    binding.write_text(MOCK_STOCK)
    (tune / 'force-missing').touch()
    run('Plain Exception during tuned import', stock, 'Exception: Unable to find library', **opt_in)


def supervisor_check(directory):
    path = Path(directory)
    supervisor = (ROOT / 'kobra-ui.sh').read_text()
    start = supervisor.index('  rc=$?')
    end = supervisor.index('  [ $rc -eq 3 ]', start)
    fragment = supervisor[start:end]
    fragment = fragment.replace('python kms_restore.py >> "$OUT" 2>&1', 'restore_console_fixture')
    shell = '''
log() { printf '%s\\n' "$*"; }
restore_console_fixture() { :; }
attempt=0
while :; do
  attempt=$((attempt + 1))
  if [ "$attempt" -eq 1 ]; then
    sh -c 'kill -USR1 $$'
  else
    [ -e .lvgl-stock ] || [ "${KOBRA_LVGL_STOCK:-}" = 1 ] || exit 1
    exit 0
  fi
''' + fragment + '''
  exit 1
done
'''
    env = {**os.environ, 'KOBRA_LVGL_TUNED': '1', 'KOBRA_LVGL_STOCK': '0'}
    subprocess.run(['sh', '-c', shell], cwd=path, env=env, check=True)
    marker = path / '.lvgl-stock'
    assert marker.exists()
    marker.unlink()
    failing = 'touch() { return 1; }\n' + shell
    subprocess.run(['sh', '-c', failing], cwd=path, env=env, check=True)
    assert not marker.exists()


with TemporaryDirectory() as directory:
    loader_checks(directory)
    supervisor_check(directory)
