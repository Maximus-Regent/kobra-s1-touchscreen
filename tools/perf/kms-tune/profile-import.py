"""Separate application source compilation from total import and the stock ABI eval."""
import ast
import compileall
import importlib.machinery
import json
import logging.handlers
import os
from pathlib import Path
import runpy
import shutil
import socket
from statistics import median
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent
LVGL = Path.home() / 'design-host/pylv'


def timed(function, *args):
    start = time.process_time_ns()
    result = function(*args)
    return result, (time.process_time_ns() - start) / 1e6


def worker(tree):
    sys.path[:0] = [str(tree), str(LVGL)]
    os.environ['KOBRA_LVGL_STOCK'] = '1'
    logging.handlers.RotatingFileHandler = lambda *_args, **_kwargs: logging.NullHandler()
    loader = importlib.machinery.SourceFileLoader
    compile_source = loader.source_to_code
    compiled = {}

    def observe_compile(self, data, path, *args, **kwargs):
        path = Path(path)
        if path.parent != tree:
            return compile_source(self, data, str(path), *args, **kwargs)
        start = time.process_time_ns()
        result = compile_source(self, data, str(path), *args, **kwargs)
        compiled[path.name] = (time.process_time_ns() - start) / 1e6
        return result

    def unexpected(*_args, **_kwargs):
        raise AssertionError('Unexpected import-time socket or file lock')

    with patch.object(loader, 'source_to_code', observe_compile), \
            patch.object(socket.socket, 'connect', unexpected), patch('fcntl.flock', unexpected):
        start = time.monotonic_ns()
        _, cpu = timed(runpy.run_path, str(tree / 'panel_app.py'))
        wall = (time.monotonic_ns() - start) / 1e6
    print(json.dumps(dict(cpu=cpu, wall=wall, compile_cpu=sum(compiled.values()), files=compiled)))


def summarize(label, samples):
    print(label, json.dumps({key: [round(median(row[key] for row in samples), 2),
                                   round(min(row[key] for row in samples), 2),
                                   round(max(row[key] for row in samples), 2)]
                             for key in ('cpu', 'wall', 'compile_cpu')}))


def profile():
    with tempfile.TemporaryDirectory(prefix='import-check-', dir=ROOT) as work:
        for name in ('base', 'l8-base'):
            cold, warm = [Path(work) / f'{name}-{mode}' for mode in ('cold', 'warm')]
            for tree in (cold, warm):
                tree.mkdir()
                for file in (ROOT / name).glob('*.py'):
                    shutil.copyfile(file, tree / file.name)
                shutil.copyfile(ROOT / 'panel_app.py', tree / 'panel_app.py')
            assert compileall.compile_dir(warm, quiet=1)
            runs = {cold: [], warm: []}
            for num in range(7):
                sequence = (cold, warm) if num % 2 == 0 else (warm, cold)
                for tree in sequence:
                    command = [sys.executable, '-B', '-I', __file__, 'worker', str(tree)]
                    runs[tree].append(json.loads(subprocess.check_output(command, text=True)))
            for tree in (cold, warm):
                summarize(tree.name, runs[tree])

    import _cffi_backend
    binding = ROOT.parent.parent / 'rk/files_3-rinkhals_opt_rinkhals_ui_lvgl___init__.py'
    module = ast.parse(binding.read_text())
    expression = next(node.args[0].value for node in ast.walk(module)
                      if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and
                      node.func.id == 'eval' and isinstance(node.args[0], ast.Constant) and
                      '_cffi_backend.FFI' in node.args[0].value)
    compiled = compile(expression, '<stock-lvgl ABI>', 'eval')
    namespace = {'_cffi_backend': _cffi_backend}
    standard = [timed(eval, expression, namespace)[1] for _ in range(15)]
    precompiled = [timed(eval, compiled, namespace)[1] for _ in range(15)]
    print(f'Stock LVGL ABI eval {len(expression)} bytes, {median(standard):.2f} ms CPU; '
          f'already-compiled expression {median(precompiled):.2f} ms CPU (15 samples)')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'worker':
        worker(Path(sys.argv[2]).resolve())
    else:
        profile()
