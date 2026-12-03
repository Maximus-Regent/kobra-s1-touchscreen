"""Refresh or check the read-only guard vendored from the stockload app."""
import argparse
import ast
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / 'app' / 'reboot_guard.py'
GENERATED = HERE.parent / 'stockload_idle.py'
FUNCTIONS = ('get', 'query', 'require', 'zero', 'check_mmu', 'preflight')
HEADER = '''"""Read-only checks from stockload. Regenerate with tests/sync-stockload-guard.py."""
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener

urlopen = build_opener(ProxyHandler({})).open

'''


def render(source):
    lines = source.read_text(encoding='utf-8').splitlines()
    nodes = {node.name: node for node in ast.parse('\n'.join(lines)).body
             if isinstance(node, ast.FunctionDef)}
    return HEADER + '\n\n\n'.join('\n'.join(lines[nodes[name].lineno - 1:nodes[name].end_lineno])
                                  for name in FUNCTIONS) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, nargs='?', default=SOURCE, help='path to reboot_guard.py')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    expected = render(args.source)
    if args.check:
        if GENERATED.read_text(encoding='utf-8') != expected:
            parser.exit(1, 'Stockload guard drifted. Run sync-stockload-guard.py and retest.\n')
    else:
        GENERATED.write_text(expected, encoding='utf-8')


if __name__ == '__main__':
    main()
