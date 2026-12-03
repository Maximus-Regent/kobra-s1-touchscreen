"""File inventory and archive verification shared by the builder and printer."""
import hashlib
import json
import os
from pathlib import PurePosixPath
import re
import shutil
import stat
import tarfile

APP = '90-kobra-ui'
MANIFEST = '.kobra-package.json'
MAGIC = 'a70d0d0a'  # SCP from the deployed CPython 3.11.6 __pycache__.
FILE_MODES = {0o644, 0o755}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inventory(root, exclude=()):
    require(root.is_dir() and not root.is_symlink(), f'Expected a real directory: {root}')
    entries = {}

    def visit(directory):
        for path in sorted(directory.iterdir()):
            name = path.relative_to(root).as_posix()
            if name in exclude:
                continue
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                entries[name] = [stat.S_IMODE(mode), None]
                visit(path)
            elif stat.S_ISREG(mode):
                entries[name] = [stat.S_IMODE(mode), digest(path)]
            else:
                raise RuntimeError(f'Unsupported filesystem entry: {path}')

    visit(root)
    return entries


def verify(root, expected, exclude=()):
    actual = inventory(root, exclude)
    if expected != actual:
        changed = sorted(name for name in expected.keys() | actual.keys()
                         if expected.get(name) != actual.get(name))
        raise RuntimeError(f'Inventory mismatch in {root}: {", ".join(changed[:10])}')


def fsync(path):
    with path.open('rb') as stream:
        os.fsync(stream.fileno())


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def sync_tree(root, entries):
    for name, (_, checksum) in reversed(list(entries.items())):
        path = root / name
        if checksum is None:
            fsync_dir(path)
        else:
            fsync(path)
    fsync_dir(root)


def write_json(path, value):
    temp = path.with_name(path.name + '.tmp')
    with temp.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)
    fsync_dir(path.parent)


def verify_tar_checksum(path):
    sidecar = path.with_name(path.name + '.sha256')
    expected = sidecar.read_text(encoding='ascii').strip()
    require(expected == f'{digest(path)}  {path.name}', 'Archive SHA256 mismatch')


def extract(path, dest):
    """Extract the builder's regular-file-only tar with exact mode and hash checks."""
    require(dest.is_dir() and not dest.is_symlink() and not any(dest.iterdir()),
            f'Extraction requires an empty directory: {dest}')
    with tarfile.open(path, 'r:') as archive:
        members = {}
        for entry in archive:
            name = PurePosixPath(entry.name)
            require(entry.name == name.as_posix() and not name.is_absolute()
                    and all(re.fullmatch(r'[A-Za-z0-9_.+-]+', part) and part != '..'
                            for part in name.parts)
                    and name.parts and entry.name not in members,
                    f'Unsafe or duplicate tar path: {entry.name}')
            require((entry.isdir() and entry.mode == 0o755)
                    or (entry.isreg() and entry.mode in FILE_MODES),
                    f'Unsupported tar entry or mode: {entry.name}')
            require(name.parts[0] not in {'.enabled', '.disabled', '.skip-once'},
                    f'Runtime marker in tar: {entry.name}')
            members[entry.name] = entry

        index = members.pop(MANIFEST, None)
        require(index is not None and index.isreg() and index.size <= 2_000_000,
                'Missing or oversized package manifest')
        with archive.extractfile(index) as stream:
            data = json.load(stream)
        require(data.get('format') == 1 and data.get('magic') == MAGIC,
                'Unsupported package format or CPython magic')
        expected = data['entries']
        require(expected.keys() == members.keys(), 'Archive paths differ from manifest')
        for name, entry in sorted(members.items()):
            mode, checksum = expected[name]
            require(mode == entry.mode and (checksum is None) == entry.isdir(),
                    f'Manifest mode/type mismatch: {name}')
            output = dest / name
            if entry.isdir():
                output.mkdir()
            else:
                with archive.extractfile(entry) as source, output.open('xb') as target:
                    shutil.copyfileobj(source, target)
                os.utime(output, (entry.mtime, entry.mtime))
            output.chmod(mode)
    verify(dest, expected)
    return expected

