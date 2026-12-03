"""Load one extracted entry point under Python -I without touching devices."""
import logging.handlers
import os
from pathlib import Path
import runpy
import sys


entry = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(entry.parent), *sys.argv[2:]]
logging.handlers.RotatingFileHandler = lambda *_args, **_kwargs: logging.NullHandler()
os.environ['KOBRA_LVGL_STOCK'] = '1'
os.environ['KOBRA_MOONRAKER'] = 'http://127.0.0.1:7199'
scope = runpy.run_path(str(entry))
if entry.name == 'fakemoon.py':
    assert scope['FakeSocket'] is not None, 'Staged WebSocket support did not load'
print(f'PASS isolated archive import: {entry.parent.name}/{entry.name}')
