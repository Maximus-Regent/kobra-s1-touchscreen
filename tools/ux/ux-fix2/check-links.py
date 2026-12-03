import re
from pathlib import Path
root = Path('scratch/ux-fix2')
links = re.findall(r'\]\(([^)]+)\)', (root / 'REPORT.md').read_text())
missing = [link for link in links if not (root / link).is_file()]
print('Broken report links:', missing)
