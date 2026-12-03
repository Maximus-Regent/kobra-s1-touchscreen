"""Check the deploy command's ordering with local fake ssh and scp."""

import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory


root = Path(__file__).resolve().parent
with TemporaryDirectory() as directory:
    tmp = Path(directory)
    app = tmp / 'app'
    package = app / 'artifacts/tuned'
    package.mkdir(parents=True)
    for path in (root / 'integ-candidate').iterdir():
        if path.is_file():
            (app / path.name).symlink_to(path)
    for path in (root / 'artifacts/tuned').iterdir():
        (package / path.name).symlink_to(path)
    log = tmp / 'calls'
    stub = tmp / 'stub'
    stub.write_text(f'''#!{sys.executable}
import json, os, sys
from pathlib import Path
name = Path(sys.argv[0]).name
with open({str(log)!r}, 'a') as log:
    print(json.dumps([name, *sys.argv[1:]]), file=log)
sys.exit(int(os.environ.get('STUB_EXIT', '0')) if name == 'scp' else 0)
''')
    stub.chmod(0o755)
    for program in ('ssh', 'scp'):
        (tmp / program).symlink_to(stub)
    script = tmp / 'deploy.sh'
    source = (root / 'kdev-deploy.sh').read_text()
    source = source.replace('APP="/home/z/kobra/project/app"', f'APP={shlex.quote(str(app))}')
    script.write_text(source)
    env = {**os.environ, 'PATH': f'{tmp}:{os.environ["PATH"]}', 'KOBRA_LVGL_TUNED': '0'}
    subprocess.run(['bash', str(script), 'deploy'], env=env, check=True)
    scp, ssh = map(json.loads, log.read_text().splitlines())
    assert any(path.endswith('/lvgl_loader.py') for path in scp)
    remote = ssh[-1]
    assert remote.index('sh app.sh stop') < remote.index('rm -f .lvgl-stock') < remote.index('nohup')
    assert 'KOBRA_LVGL_TUNED=0' in remote
    log.unlink()
    rejected = subprocess.run(['bash', str(script), 'deploy'], env={**env, 'STUB_EXIT': '1'})
    assert rejected.returncode != 0 and len(log.read_text().splitlines()) == 1
    log.unlink()
    tuned = {**env, 'KOBRA_LVGL_TUNED': '1'}
    subprocess.run(['bash', str(script), 'deploy'], env=tuned, check=True)
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert any(str(call[-1]).endswith('/lvgl-arm-linux-uclibc.so.next') for call in calls)
    assert 'KOBRA_LVGL_TUNED=1' in calls[-1][-1]
    log.unlink()
    library = package / 'lvgl-arm-linux-uclibc.so'
    library.unlink()
    library.write_bytes(b'corrupt ELF')
    rejected = subprocess.run(['bash', str(script), 'deploy'], env=tuned, capture_output=True)
    assert rejected.returncode != 0 and not log.exists()
print('Deploy copy ordering, marker reset, opt-in staging, and copy and integrity failures passed')
