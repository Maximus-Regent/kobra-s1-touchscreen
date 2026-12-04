"""Build an ARM app tar and smoke-import its exact extracted payload on the host."""
import argparse
import ast
from datetime import datetime, timezone
import importlib
from importlib.util import MAGIC_NUMBER, cache_from_source
import json
import logging.handlers
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tree import MAGIC, MANIFEST, digest, extract, inventory, require

TUNED = Path('artifacts/tuned')
FX_SNAPSHOT_SHA256 = 'b0cab191175b3bdb39dfaafbcb27fb680cf95830a22f84d0b856883d3922a76d'
EXECUTABLES = {'boot-player', 'hero_tint_worker'}
HOST_FILES = {'pack_turntable.py', 'setup.py', 'conftest.py', 'SHA256SUMS'}
HOST_DIRS = {'__pycache__', 'cache', 'check', 'checks', 'test', 'tests', 'fixtures', 'testdata'}
RUNTIME_MARKERS = {'.enabled', '.disabled', '.skip-once', MANIFEST}


def skip(path, tuned):
    name = path.name.lower()
    return (name.startswith(('.', 'check-', 'check_', 'test-', 'test_', 'fixture-', 'fixture_', 'build-'))
            or name in HOST_FILES or name in HOST_DIRS or name in RUNTIME_MARKERS
            or path.suffix in {'.c', '.h', '.o', '.md', '.pyc', '.pyo', '.orig', '.rej'}
            or (path == TUNED and not tuned))


def copy_tree(source, dest, tuned):
    def visit(directory):
        for path in sorted(directory.iterdir()):
            relative = path.relative_to(source)
            if skip(relative, tuned):
                continue
            require(not path.is_symlink(), f'Assemble dependency as a regular file: {path}')
            target = dest / relative
            if path.is_dir():
                target.mkdir(mode=0o755)
                target.chmod(0o755)
                visit(path)
            else:
                require(path.is_file(), f'Unsupported app file: {path}')
                shutil.copy2(path, target)
                target.chmod(0o755 if path.suffix == '.sh' or path.name in EXECUTABLES else 0o644)

    visit(source)


def check_arm(path, executable):
    with path.open('rb') as stream:
        header = stream.read(52)
    allowed = {2, 3} if executable else {3}
    require(len(header) == 52 and header[:7] == b'\x7fELF\x01\x01\x01'
            and int.from_bytes(header[16:18], 'little') in allowed
            and int.from_bytes(header[18:20], 'little') == 40,
            f'Expected a 32-bit little-endian ARM ELF: {path}')


def check_snapshot(root):
    path = root / 'fx_snapshot.so'
    require(path.is_file() and not path.is_symlink(), 'Required package file missing: fx_snapshot.so')
    require(digest(path) == FX_SNAPSHOT_SHA256,
            f'Wrong fx_snapshot.so SHA-256; expected {FX_SNAPSHOT_SHA256}')


def check_payload(root, tuned):
    for name in ('main.py', 'moon.py', 'app.sh', 'app.json', 'kobra-ui.sh',
                 'hero_tint_worker', 'kms_display.py', 'hero/kobra_printer/manifest.json',
                 'fonts/Inter-Bold.ttf', 'fonts/Inter-ExtraBold.ttf',
                 'fonts/Inter-Medium.ttf', 'fonts/Inter-SemiBold.ttf'):
        require((root / name).is_file() and (root / name).stat().st_size > 0,
                f'Required package file missing or empty: {name}')
    required = list(root.rglob('ui_transition.so'))
    require(len(required) == 1, f'Expected one bundled ui_transition.so, got {len(required)}')
    check_snapshot(root)
    require(list(root.rglob('fx_snapshot.so')) == [root / 'fx_snapshot.so'],
            'Expected exactly one fx_snapshot.so at the app root')
    legacy = list(root.rglob('libinstant_fx.so'))
    require(len(legacy) <= 1, f'Expected at most one bundled libinstant_fx.so, got {len(legacy)}')
    if not legacy:
        print('Note: optional libinstant_fx.so is absent; the legacy composer is unavailable.', flush=True)
    for path in root.rglob('*.so'):
        check_arm(path, executable=False)
    for name in EXECUTABLES:
        if (root / name).exists():
            check_arm(root / name, executable=True)
    if tuned:
        binding = root / TUNED / 'lvgl' / '__init__.py'
        require(binding.is_file() and (binding.parent / 'lvgl-arm-linux-uclibc.so').is_file(),
                'Opt-in tuned LVGL is missing its binding or library')
        require(set((root / TUNED).rglob('*.py')) == {binding},
                'The tuned import check expects a single-file Rinkhals Python binding')


def literal_import(node):
    if not isinstance(node, ast.Call) or not node.args:
        return None
    function = node.func
    is_import = (isinstance(function, ast.Name) and function.id == '__import__'
                 or isinstance(function, ast.Attribute) and function.attr == 'import_module'
                 and isinstance(function.value, ast.Name) and function.value.id == 'importlib')
    name = node.args[0]
    return name.value if is_import and isinstance(name, ast.Constant) and isinstance(name.value, str) else None


def import_dependency(name, package, root):
    module = importlib.import_module(name, package)
    top = module.__name__.split('.')[0]
    if top not in sys.stdlib_module_names and top not in {'lvgl', 'cffi'}:
        origin = getattr(module, '__file__', None)
        namespace = getattr(module, '__path__', ())
        require((origin is not None and Path(origin).resolve().is_relative_to(root))
                or (namespace and all(Path(part).resolve().is_relative_to(root) for part in namespace)),
                f'Third-party dependency is absent from the archive: {module.__name__}')
    return module


def import_exact(root, host_paths, tuned, host_so):
    # These are explicit host adapters. -I ignores PYTHONPATH and the caller's cwd.
    app_sources = sorted(path for path in root.rglob('*.py')
                         if not path.relative_to(root).is_relative_to(TUNED))
    sys.path[0:1] = [str(root), *host_paths]
    os.environ['KOBRA_LVGL_STOCK'] = '0' if tuned else '1'
    if tuned:
        require(host_so is not None, '--with-tuned-lvgl requires --host-lvgl-so')
        with tempfile.TemporaryDirectory() as temp:
            # The Rinkhals binding looks in cwd before alongside its __init__.py.
            Path(temp, 'lvgl-arm-linux-uclibc.so').symlink_to(host_so)
            sys.path.insert(0, str(root / TUNED))
            os.chdir(temp)
            try:
                binding = importlib.import_module('lvgl')
                require(Path(binding.__file__).resolve().is_relative_to(root / TUNED),
                        'Expected to import the bundled tuned binding')
            finally:
                os.chdir(root)
                sys.path.remove(str(root / TUNED))
    else:
        os.chdir(root)

    modules = {}
    for path in app_sources:
        parts = path.relative_to(root).with_suffix('').parts
        name = '.'.join(parts[:-1] if parts[-1] == '__init__' else parts)
        require(name and all(part.isidentifier() for part in name.split('.')),
                f'Invalid Python module filename: {path}')
        module = importlib.import_module(name)
        require(Path(module.__file__).resolve() == path, f'{name} resolved outside its archive path')
        modules[path] = module

    # Include imports inside callbacks, optional paths and __main__ blocks.
    for path, module in modules.items():
        for node in ast.walk(ast.parse(path.read_bytes(), filename=str(path))):
            try:
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        import_dependency(alias.name, module.__package__, root)
                elif isinstance(node, ast.ImportFrom):
                    imported = import_dependency('.' * node.level + (node.module or ''),
                                                 module.__package__, root)
                    for alias in node.names:
                        if alias.name != '*' and not hasattr(imported, alias.name):
                            import_dependency(f'{imported.__name__}.{alias.name}', module.__package__, root)
                else:
                    name = literal_import(node)
                    if name:
                        import_dependency(name, module.__package__, root)
            except (ImportError, RuntimeError) as error:
                raise RuntimeError(f'{path.relative_to(root)}:{node.lineno}: {error}') from error
    print(f'Isolated host import passed for all {len(modules) + int(tuned)} archived Python modules',
          flush=True)


def build(args):
    require(sys.implementation.name == 'cpython' and sys.version_info[:2] == (3, 11),
            'Run with a native host CPython 3.11')
    require(MAGIC_NUMBER.hex() == MAGIC, f'Host magic differs from printer magic {MAGIC}')
    src = args.app_tree.resolve(strict=True)
    out = args.output_dir.resolve()
    require(src.is_dir() and not out.is_relative_to(src), 'Output directory must be outside the source tree')
    out.mkdir(parents=True, exist_ok=True)
    epoch = args.source_date_epoch
    require(epoch is None or 0 <= epoch <= 0xffffffff,
            'SOURCE_DATE_EPOCH must fit the unsigned 32-bit bytecode timestamp')
    date = datetime.now(timezone.utc) if epoch is None else datetime.fromtimestamp(epoch, timezone.utc)
    name = f"kobra-ui-{date.strftime('%Y%m%dT%H%M%S%fZ')}.tar"
    python = sys.executable
    host_paths = [str(path.resolve(strict=True)) for path in args.host_path]
    if not host_paths:
        fallback = Path.home() / 'design-host/pylv'
        if fallback.is_dir():
            host_paths = [str(fallback)]
    host_so = args.host_lvgl_so.resolve(strict=True) if args.host_lvgl_so else None
    with tempfile.TemporaryDirectory(prefix='.kobra-build-', dir=out) as temp:
        temp = Path(temp)
        payload = temp / 'payload'
        payload.mkdir()
        copy_tree(src, payload, args.with_tuned_lvgl)
        check_payload(payload, args.with_tuned_lvgl)
        for path in sorted(payload.rglob('*.py')):
            if epoch is not None:
                # CPython validates timestamp bytecode against the extracted source's mtime.
                os.utime(path, (epoch, epoch))
            pyc = Path(cache_from_source(str(path)))
            py_compile.compile(str(path), str(pyc), path.relative_to(payload).as_posix(),
                               doraise=True, optimize=0,
                               invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
            with pyc.open('rb') as stream:
                require(stream.read(4) == MAGIC_NUMBER, f'Unexpected bytecode magic: {pyc}')
            pyc.parent.chmod(0o755)
            pyc.chmod(0o644)
        entries = inventory(payload)
        manifest = payload / MANIFEST
        manifest.write_text(json.dumps({'format': 1, 'magic': MAGIC, 'entries': entries},
                                       sort_keys=True) + '\n', encoding='utf-8')
        manifest.chmod(0o644)
        archive = temp / name

        def release_metadata(entry):
            entry.uid = entry.gid = 0
            entry.uname = entry.gname = ''
            entry.mtime = epoch
            return entry

        with tarfile.open(archive, 'w', format=tarfile.USTAR_FORMAT) as tar:
            for entry in sorted([*entries, MANIFEST]):
                tar.add(payload / entry, arcname=entry, recursive=False,
                        filter=release_metadata if epoch is not None else None)
        fresh = temp / 'extracted'
        fresh.mkdir()
        extract(archive, fresh)
        # Bytecode-only failure and missing source are both checked by the exact extraction above.
        subprocess.run([python, '-I', '-B', __file__, '--smoke', str(fresh),
                        json.dumps(host_paths), str(int(args.with_tuned_lvgl)), str(host_so or '')],
                       cwd=fresh, check=True, timeout=60)
        sha = temp / (name + '.sha256')
        sha.write_text(f'{digest(archive)}  {name}\n', encoding='ascii')
        archive.rename(out / name)
        sha.rename(out / sha.name)
    print(out / name)
    print(out / sha.name)


def main():
    if sys.argv[1:2] == ['--smoke']:
        _, _, root, paths, tuned, so = sys.argv
        with tempfile.TemporaryDirectory(prefix='kobra-import-logs-') as logs:
            handler = logging.handlers.RotatingFileHandler

            def isolated_log(filename, *args, **kwargs):
                target = Path(filename)
                if target.parent == Path('/tmp'):
                    target = Path(logs) / target.name
                return handler(target, *args, **kwargs)

            logging.handlers.RotatingFileHandler = isolated_log
            import_exact(Path(root), json.loads(paths), tuned == '1', Path(so) if so else None)
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app_tree', type=Path)
    parser.add_argument('--output-dir', type=Path, default=Path.cwd())
    parser.add_argument('--host-path', type=Path, action='append', default=[],
                        help='host-only Python import directory (repeatable)')
    parser.add_argument('--with-tuned-lvgl', action='store_true')
    parser.add_argument('--host-lvgl-so', type=Path, help='host counterpart for the opt-in tuned binding')
    parser.add_argument('--source-date-epoch', type=int, default=os.environ.get('SOURCE_DATE_EPOCH'),
                        help='reproducible archive and bytecode timestamp (default: SOURCE_DATE_EPOCH)')
    build(parser.parse_args())


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError, py_compile.PyCompileError) as error:
        sys.exit(f'build-package: {error}')

