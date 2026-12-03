"""Durable sequence numbers, rollback pointers, and verified app snapshots."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from tree import digest, fsync_dir, inventory, require, sync_tree, verify, write_json

SNAPSHOT = re.compile(r'(good|rolled-back)-\d{12}')
BUILD = '.kobra-deploy-seq'
EXCLUDED = {'.enabled', '.disabled', '.skip-once', 'cache'}


def build_id(live):
    try:
        return int((live / BUILD).read_text())
    except FileNotFoundError:
        return 0


def source_size(root):
    total = 0
    for directory, dirs, files in os.walk(root):
        if Path(directory) == root:
            dirs[:] = [d for d in dirs if d not in EXCLUDED]
        total += os.stat(directory).st_blksize
        for name in files:
            info = (Path(directory) / name).lstat()
            total += max(info.st_size, info.st_blocks * 512)
    return total


class Journal:
    def __init__(self, root, *, read_only=False):
        self.root = root
        self.path = root / 'journal.json'
        if not read_only:
            self.path.with_suffix('.json.tmp').unlink(missing_ok=True)
        self.exists = self.path.is_file()
        if self.exists:
            self.data = json.loads(self.path.read_text())
            require(self.data.get('version') == 1, 'Unrecognized rollback journal')
        else:
            self.data = dict(version=1, sequence=0, last_good=0, previous_good=None,
                             pending=None, backups={})

    def save(self):
        write_json(self.path, self.data)

    def reserve(self):
        self.data['sequence'] += 1
        self.save()
        return self.data['sequence']

    def target(self, explicit):
        if explicit is not None:
            return explicit
        pending = self.data['pending']
        if pending:
            return pending['new'] if pending.get('mode') == 'rollback' else pending['old']
        return self.data['previous_good']

    def entry(self, seq):
        entry = self.data['backups'].get(str(seq))
        require(entry is not None and entry['kind'] == 'good', f'No retained good backup for sequence {seq}')
        require(SNAPSHOT.fullmatch(entry['name']), 'Invalid backup name in journal')
        directory = self.root / entry['name']
        manifest = json.loads((directory / 'manifest.json').read_text())
        require(manifest['build'] == seq and manifest['kind'] == 'good', 'Backup manifest identity mismatch')
        verify(directory / 'app', manifest['entries'])
        return directory / 'app', manifest['entries']

    def snapshot(self, live, build, number, fail):
        if not live.is_dir():
            return
        if str(build) in self.data['backups']:
            self.entry(build)
            return
        name = f'good-{number:012d}'
        final = self.root / name
        partial = final.with_name(name + '.partial')
        partial.mkdir(mode=0o700)
        try:
            expected = inventory(live, EXCLUDED)
            dst = partial / 'app'
            dst.mkdir(mode=0o755)
            paths = [str(path) for path in live.iterdir() if path.name not in EXCLUDED]
            if paths:
                subprocess.run(['cp', '-a', *paths, str(dst)], check=True)
            fail()
            (dst / '.disabled').touch()
            (dst / '.disabled').chmod(0o644)
            expected['.disabled'] = [0o644, digest(dst / '.disabled')]
            verify(dst, expected)
            sync_tree(dst, expected)
            write_json(partial / 'manifest.json', dict(
                build=build, sequence=number, kind='good', entries=expected,
                label=datetime.now(timezone.utc).isoformat(timespec='seconds')))
            partial.rename(final)
            fsync_dir(self.root)
            self.data['backups'][str(build)] = dict(name=name, kind='good', sequence=number)
            self.save()
            print(f'Verified good snapshot for build {build}', flush=True)
        finally:
            if partial.exists():
                shutil.rmtree(partial)

    def prune(self):
        backups = self.data['backups']
        newest = sorted(backups, key=lambda key: backups[key]['sequence'], reverse=True)
        current = str(self.data['last_good'])
        protected = {current, str(self.data['previous_good'])} & backups.keys()
        keep = protected | set([key for key in newest if key not in protected][:2 - len(protected)])
        retained = {key: entry for key, entry in backups.items() if key in keep}
        if retained != backups:
            self.data['backups'] = retained
            self.save()
        names = {entry['name'] for entry in retained.values()}
        for directory in self.root.iterdir():
            owned = SNAPSHOT.fullmatch(directory.name.removesuffix('.partial'))
            if owned and directory.name not in names and directory.is_dir() and not directory.is_symlink():
                shutil.rmtree(directory)
        fsync_dir(self.root)

