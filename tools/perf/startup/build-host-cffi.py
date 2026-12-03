#!/usr/bin/env python3
"""Move the generated LVGL CFFI initializer out of its runtime eval for host profiling."""
import ast
import compileall
from pathlib import Path
import sys


original = Path.home() / 'design-host/pylv/lvgl'
target = Path(sys.argv[1]) / 'lvgl'
target.mkdir(parents=True, exist_ok=True)
wrapper = (original / '__init__.py').read_text()
start = next(line for line in wrapper.splitlines() if line.startswith('    ffi = eval('))
expression = ast.parse(start.strip()).body[0].value
if expression.func.id != 'eval' or not expression.args[0].value.startswith('_cffi_backend.FFI('):
    raise RuntimeError('unexpected LVGL CFFI generator format')
(target / '_abi.py').write_text('import _cffi_backend\nffi = ' + expression.args[0].value + '\n')
(target / '__init__.py').write_text(wrapper.replace(start, '    from ._abi import ffi', 1))
library = target / 'lvgl-arm-linux-uclibc.so'
if not library.exists():
    library.symlink_to((original / library.name).resolve())
if not compileall.compile_dir(target, quiet=1):
    raise RuntimeError('LVGL host bytecode compilation failed')
