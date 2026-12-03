"""Send stock tools as a single script with exactly the requested entry point."""
from pathlib import Path
import sys

common, marker, entry_point = Path('stock-benchmark.py').read_text().partition("\nif __name__ == '__main__':\n")
if not marker or entry_point.strip() != 'run()':
    raise RuntimeError('Unexpected common benchmark entry point')
target = Path(sys.argv[1])
guard = ''
if target.name == 'stock-boot.py':
    guard, marker, _ = Path('retirement/app/reboot_guard.py').read_text().partition("\nif __name__ == '__main__':\n")
    if not marker:
        raise RuntimeError('Unexpected reboot guard entry point')
combined = common + '\n\n' + guard + '\n\n' + target.read_text()
compile(combined, sys.argv[1], 'exec')
print(combined, end='')
