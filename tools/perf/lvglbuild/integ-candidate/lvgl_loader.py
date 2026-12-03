"""Select the LVGL library before the app initializes the display."""

import importlib
import os
import sys

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_STOCK_PACKAGE = '/useremain/rinkhals/.current/opt/rinkhals/ui/lvgl'
_LIBRARY = 'lvgl-arm-linux-uclibc.so'
_STOCK_BINDING_SHA256 = '158aa37f65566a85805392d0732a4aace7763605f38aba1413a9b158214dc2a8'
_TUNED_SHA256 = 'a8d1362bbe58c114bb74b4aba86cc080c2eebb6dd79ca71ad43b1ef649ac60ed'


def _check_sha256(path, expected):
    from hashlib import file_digest

    with open(path, 'rb') as source:
        actual = file_digest(source, 'sha256').hexdigest()
    if actual != expected:
        raise ValueError(f'SHA-256 mismatch for {path}')


def _import_from(directory):
    # The verified binding checks cwd first. Keep the stock package on
    # sys.path so Python imports its existing bytecode cache in both modes.
    previous = os.getcwd()
    try:
        os.chdir(directory)
        return importlib.import_module('lvgl')
    finally:
        os.chdir(previous)


def _load():
    stock_binding = os.path.join(_STOCK_PACKAGE, '__init__.py')
    if os.path.isfile(stock_binding):
        sys.path.insert(0, os.path.dirname(_STOCK_PACKAGE))
        stock_dir = _STOCK_PACKAGE
    else:
        # The headless renderer supplies its own binding on the import path.
        stock_dir = None

    reason = None
    if os.environ.get('KOBRA_LVGL_TUNED') == '1':
        if os.environ.get('KOBRA_LVGL_STOCK') == '1':
            reason = 'KOBRA_LVGL_STOCK=1'
        elif os.path.exists(os.path.join(_APP_DIR, '.lvgl-stock')):
            reason = 'a previous UI crash disabled tuned LVGL (.lvgl-stock)'
        elif 'lvgl' in sys.modules:
            reason = 'LVGL was already imported'
        else:
            tuned_dir = os.path.join(_APP_DIR, 'artifacts', 'tuned')
            try:
                _check_sha256(stock_binding, _STOCK_BINDING_SHA256)
                _check_sha256(os.path.join(tuned_dir, _LIBRARY), _TUNED_SHA256)
                return _import_from(tuned_dir), None
            except Exception as exc:
                # The binding raises plain Exception if it cannot find the library.
                reason = f'{type(exc).__name__}: {exc}'

    module = _import_from(stock_dir) if stock_dir else importlib.import_module('lvgl')
    return module, reason


lv, _fallback_reason = _load()


def log_selection(log):
    if _fallback_reason:
        log.warning('Using stock LVGL: %s', _fallback_reason)
    log.info('LVGL library %s', getattr(lv, '_library_path', '<host binding>'))
