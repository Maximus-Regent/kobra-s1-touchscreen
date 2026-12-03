"""Restore the frozen renderer with the stockless-capable supervisor and safe controls."""
import ast
from pathlib import Path
import sys


def app_methods(lines):
    module = ast.parse(''.join(lines))
    app = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == 'App')
    return {node.name: node for node in app.body if isinstance(node, ast.FunctionDef)}


def recovery_main(base, retirement):
    original = base.read_text().splitlines(keepends=True)
    safe = retirement.read_text().splitlines(keepends=True)
    old, new = app_methods(original), app_methods(safe)
    calls = ('settings_actions', 'to_stock', 'reboot', 'scr_offline', 'offline_actions', 'error_actions')
    replacements = {}
    for name in calls:
        method = new[name]
        lines = safe[method.lineno - 1:method.end_lineno]
        if name in ('reboot', 'offline_actions'):
            helper = new['system_reboot' if name == 'reboot' else 'schedule_stock_screen']
            lines = lines + ['\n'] + safe[helper.lineno - 1:helper.end_lineno]
        replacements[old[name].lineno - 1] = old[name].end_lineno, lines

    for first, (last, lines) in sorted(replacements.items(), reverse=True):
        original[first:last] = lines
    where = original.index('        self.first_frame_rendered = False\n')
    original.insert(where + 1, '        self.reboot_pending = False\n')
    source = ''.join(original)
    ast.parse(source)
    base.write_text(source)


if __name__ == '__main__':
    recovery_main(Path(sys.argv[1]), Path(sys.argv[2]))
