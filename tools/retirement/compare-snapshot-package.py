"""Verify the new release differs from the audited tar by one runtime file."""
import csv
import hashlib
import json
from pathlib import Path
import sys
import tarfile


MANIFEST = '.kobra-package.json'
SNAPSHOT = 'fx_snapshot.so'
BASELINE_SHA = 'b9114c09a1c6d300f637ef3cb76accad4e6048b06b690bc3e908f7b7a4036973'
SNAPSHOT_SHA = 'b0cab191175b3bdb39dfaafbcb27fb680cf95830a22f84d0b856883d3922a76d'


def inventory(path):
    members = {}
    with tarfile.open(path) as archive:
        for member in archive:
            assert member.isfile() or member.isdir(), member.name
            assert member.name not in members, member.name
            data = archive.extractfile(member).read() if member.isfile() else None
            members[member.name] = member.mode, hashlib.sha256(data).hexdigest() if data is not None else None
            if member.name == MANIFEST:
                manifest = json.loads(data)
    assert {name: tuple(item) for name, item in manifest['entries'].items()} == {
        name: value for name, value in members.items() if name != MANIFEST}
    return members, manifest


if __name__ == '__main__':
    baseline, candidate, report = map(Path, sys.argv[1:])
    with baseline.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == BASELINE_SHA
    previous, base_manifest = inventory(baseline)
    current, new_manifest = inventory(candidate)
    with report.open('w', newline='') as stream:
        tsv = csv.writer(stream, delimiter='\t', lineterminator='\n')
        tsv.writerow(('path', 'change', 'baseline SHA-256', 'candidate SHA-256'))
        for name in sorted(previous.keys() | current.keys()):
            status = ('added' if name not in previous else 'removed' if name not in current else
                      'unchanged' if previous[name] == current[name] else 'changed')
            tsv.writerow((name, status, previous.get(name, (None, None))[1], current.get(name, (None, None))[1]))
    assert current.pop(SNAPSHOT) == (0o644, SNAPSHOT_SHA)
    assert current.pop(MANIFEST) != previous.pop(MANIFEST)
    assert new_manifest['entries'].pop(SNAPSHOT) == [0o644, SNAPSHOT_SHA]
    assert base_manifest == new_manifest
    assert previous == current
    print(f'Compared {len(previous)} unchanged file/directory entries and all bytecode; '
          'only fx_snapshot.so added. Manifest updates only that entry.')
