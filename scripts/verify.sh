#!/usr/bin/env bash
# Host-side checks for the repository.
#   scripts/verify.sh            check app metadata, manifests, Python syntax, and image metadata
#   scripts/verify.sh --update   regenerate app/SHA256SUMS after an intentional change under app/
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root/app"

py=${PYTHON:-python3}
echo "== app metadata ASCII"
"$py" - <<'PY'
from pathlib import Path

for path in sorted(Path('.').glob('*.json')):
    if path.is_file() and not path.read_bytes().isascii():
        raise SystemExit(f'app/{path.name}: app metadata must contain only ASCII bytes')
print('ok')
PY

manifest() {
    find . -type f ! -name SHA256SUMS ! -path '*/__pycache__/*' ! -path './cache/*' -print0 |
        LC_ALL=C sort -z | xargs -0 sha256sum
}

if [[ ${1:-} == --update ]]; then
    manifest > SHA256SUMS
    echo "app/SHA256SUMS: $(wc -l < SHA256SUMS) files"
    exit 0
fi

if grep -q 'version https://git-lfs' assets/hero.bin 2>/dev/null; then
    echo "LFS objects are not checked out; run: git lfs install && git lfs pull" >&2
    exit 1
fi

echo "== app manifest"
diff <(manifest | sed 's/ \*/  /') <(sed 's/ \*/  /' SHA256SUMS) >/dev/null || {
    echo "app/ differs from app/SHA256SUMS:" >&2
    diff <(manifest | sed 's/ \*/  /') <(sed 's/ \*/  /' SHA256SUMS) | head -20 >&2
    exit 1
}
echo "ok ($(wc -l < SHA256SUMS) files)"

echo "== native binaries"
(cd "$root" && sha256sum -c --quiet native/SHA256SUMS) && echo ok

echo "== main.py parser token budget"
"$py" - "$root/app/main.py" <<'PY'
import sys
import tokenize

limit = 65_536
skip = {tokenize.COMMENT, tokenize.NL, tokenize.ENCODING}
with open(sys.argv[1], 'rb') as source:
    count = sum(token.type not in skip for token in tokenize.tokenize(source.readline))

headroom = limit - count
print(f'app/main.py: {count:,} parser tokens ({headroom:,} below the {limit:,}-token limit)', flush=True)
if headroom <= 0:
    sys.exit("FAIL: CPython's parser token array grows here, adding about 4 MiB at startup on x86-64. "
             "Move code out of app/main.py.")
if headroom < 2_000:
    print('WARN: fewer than 2,000 parser tokens remain. Move code out of app/main.py to preserve startup memory.',
          file=sys.stderr)
PY

echo "== python byte-compile"
"$py" - "$root" <<'PY'
import pathlib, sys
root = pathlib.Path(sys.argv[1])
bad = 0
files = [p for d in ('app', 'deploy', 'tools', 'native', 'model3d') for p in (root / d).rglob('*.py')]
for path in files:
    try:
        compile(path.read_bytes(), str(path), 'exec')
    except SyntaxError as error:
        bad += 1
        print(f'{path.relative_to(root)}: {error}', file=sys.stderr)
print(f'ok ({len(files)} files)' if not bad else f'{bad} file(s) failed')
sys.exit(1 if bad else 0)
PY

echo "== documentation image privacy"
(cd "$root" && "$py" tools/image-privacy.py docs/media)
