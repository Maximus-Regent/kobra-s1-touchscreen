"""Build and validate the host-only archive for one L8 panel session."""
import ast
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import zlib


INTEG = Path(__file__).resolve().parent
SCRATCH = INTEG.parent
PERF = SCRATCH / 'perf'
RENDER = PERF / 'render'
L8 = INTEG / 'stack' / 'L8-pre-kms'
STAGE = Path(sys.argv[1]).resolve()
TOOLS = STAGE / 'tools'
DESIGN_PLAN = os.environ.get('PANEL_DESIGN_PLAN')
TAIL_RECORD = os.environ.get('PANEL_TAIL_RECORD') == '1'
PERFORMANCE = os.environ.get('PANEL_FINAL_PERF') == '1'
ADAPTIVE = os.environ.get('PANEL_FINAL_ADAPTIVE') == '1'
ADAPTIVE_R3 = os.environ.get('PANEL_ADAPTIVE_R3') == '1'
if ADAPTIVE_R3 and not ADAPTIVE:
    raise RuntimeError('Adaptive r3 requires the guarded adaptive runner')
IDLE_AB = os.environ.get('PANEL_FINAL_IDLE_AB') == '1'
PRODUCTION_RAIL = os.environ.get('PANEL_PRODUCTION_RAIL') == '1'
RELEASE_TABS = os.environ.get('PANEL_RELEASE_TABS') == '1'
LIVE_TABS = os.environ.get('PANEL_LIVE_TABS') == '1'
DIRTY_TABS = os.environ.get('PANEL_DIRTY_TABS') == '1'
CADENCE_TABS = os.environ.get('PANEL_CADENCE_TABS') == '1'
MORNING_ART = os.environ.get('PANEL_MORNING_ART') == '1'
R5_LATENCY = os.environ.get('PANEL_R5_LATENCY') == '1'
if R5_LATENCY and not MORNING_ART:
    raise RuntimeError('Separated scheduler attribution requires the morning suite')
if MORNING_ART and not CADENCE_TABS:
    raise RuntimeError('The morning release hold requires the cadence audit')
if CADENCE_TABS and not DIRTY_TABS:
    raise RuntimeError('Cadence measurements require the dirty repair hold')
if DIRTY_TABS and not LIVE_TABS:
    raise RuntimeError('Dirty repair measurements require the live tab hold')
if LIVE_TABS and not RELEASE_TABS:
    raise RuntimeError('Live telemetry measurements require the release tab hold')
COMBINED = os.environ.get('PANEL_COMBINED_TAB_MEMORY') == '1'
if COMBINED and not (RELEASE_TABS and ADAPTIVE and ADAPTIVE_R3):
    raise RuntimeError('Combined tab and memory hold requires the tab and memory stages')
TOOLS.mkdir()
(STAGE / 'gcodes').mkdir()


def compile_tree():
    for path in STAGE.rglob('*.py'):
        compile(path.read_bytes(), str(path), 'exec')


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError(f'Unexpected fixture anchor: {old}')
    return text.replace(old, new, 1)


def main_source(source):
    source = source.replace("'/tmp/kobra-ui-app.pid'", "os.environ['KOBRA_APP_PID_PATH']")
    source = source.replace("'/tmp/kobra-ui.log'", "os.environ['KOBRA_LOG_PATH']")
    for method in ('keep_stock_paused', 'reboot', 'delete_file', 'to_stock'):
        behavior = '        return\n' if method == 'keep_stock_paused' else '        raise RuntimeError("Panel safety guard")\n'
        source, hits = re.subn(r'(^    def ' + method + r'\([^\n]+\):\n).*?(?=^    def |^    # |^[^ \n]|\Z)',
                              lambda m: m[1] + behavior + '\n', source, flags=re.M | re.S)
        if hits != 1:
            raise RuntimeError(f'Panel guard failed to find {method}')
    return replace_once(source, '        App().run()\n',
                        "        app = App()\n        with open(os.environ['KOBRA_BENCH_RUN'] + '/app.ready', 'w'):\n"
                        '            pass\n        app.run()\n')


def stage_source(source, name, manifest, kms=None):
    subprocess.run(['sha256sum', '-c', manifest], cwd=source, stdout=subprocess.DEVNULL, check=True)
    destination = STAGE / name
    destination.mkdir()
    if '/ac_lib/lib/third_lib' in (source / 'kobra-ui.sh').read_text():
        (destination / 'vendor-library-path').touch()
    for path in source.glob('*.py'):
        shutil.copyfile(path, destination / path.name)
    if kms is not None:
        # The full export also touches the supervisor. This run starts Python directly.
        subprocess.run(['git', 'apply', '--include=*.py', str(kms)], cwd=destination, check=True)
        deltas = [PERF / 'idle' / 'PATCH-COMPAT-DELTA.diff',
                  PERF / 'startup' / 'PATCH-NOFLASH-DELTA.diff',
                  PERF / 'files-fast' / 'PATCH-MEMGATE-DELTA.diff',
                  PERF / 'files-fast' / 'PATCH-SCALER-DELTA.diff']
        for patch in deltas:
            if patch.is_file():
                subprocess.run(['git', 'apply', str(patch)], cwd=destination, check=True)
                shutil.copy2(patch, STAGE / patch.name)
    (destination / 'source.sha256').write_text(''.join(
        f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n'
        for path in sorted(destination.glob('*.py'))))
    main = destination / 'main.py'
    body = main_source(main.read_text())
    if TAIL_RECORD and name == 'l8-kms':
        body = replace_once(body, "        app = App()\n", "        app = App()\n"
                            "        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'tools'))\n"
                            '        from panel_tail_stages import install\n'
                            '        dump_tail = install(app)\n')
        body = replace_once(body, '        app.run()\n', '        try:\n'
                            '            app.run()\n        finally:\n'
                            "            dump_tail(os.path.join(os.environ['KOBRA_BENCH_RUN'], 'files-stages.jsonl'))\n")
    if ADAPTIVE and name == 'l8-kms':
        body = replace_once(body, '        app = App()\n',
                            "        sys.modules['main'] = sys.modules['__main__']\n"
                            '        from panel_design_app import build\n'
                            '        app = build()\n')
    main.write_text(body)
    moon = destination / 'moon.py'
    text = replace_once(moon.read_text(), "GCODES = '/userdata/app/gk/printer_data/gcodes'",
                        "GCODES = os.environ['KOBRA_INTEG_FIXTURE_GCODES']")
    moon.write_text(text)
    (destination / 'fonts').symlink_to('/useremain/home/rinkhals/apps/90-kobra-ui/fonts')
    if name != 'ready':
        snapshot = PERF / 'instant-nav' / 'build' / 'fx_snapshot.so'
        # ELFCLASS32, little endian, EM_ARM.
        header = snapshot.read_bytes()[:20]
        if header[:6] != b'\x7fELF\x01\x01' or header[18:20] != b'\x28\x00':
            raise RuntimeError('The Instant-nav snapshot companion must be ARM ELF')
        shutil.copy2(snapshot, destination)


stage_source(INTEG / 'app', 'ready', INTEG / 'SHA256SUMS')
stage_source(L8 / 'app', 'l8', L8 / 'SHA256SUMS')
kms = PERF / 'kms-tune' / 'PATCH-INTEG.diff'
def supervise_source(app, destination):
    source = (app / 'kobra-ui.sh').read_text()
    source = replace_once(source, '. ./kms-tunables.sh', 'kms_tunables() { return 0; }')
    source = replace_once(source, 'echo $$ > /tmp/kobra-ui.pid', 'echo $$ > "$KOBRA_CAPTURE_DIR/supervisor.pid"')
    source = replace_once(source, 'OUT=/tmp/kobra-ui.out', 'OUT="$KOBRA_CAPTURE_DIR/supervisor.log"')
    source = replace_once(source, 'http://127.0.0.1:7125/', 'http://127.0.0.1:7199/')
    source = replace_once(source, 'until pause_stock; do sleep 1; done', 'stock_paused || exit 70')
    source = replace_once(source, 'touch ./.skip-once; sync; reboot; exit 0',
                          'exit 70 # An isolated fixture never reboots the printer.')
    source = source.replace('/tmp/kobra-ui-boot.$$', '/tmp/integ/boot.$$')
    (destination / 'kobra-ui.sh').write_text(source)


if candidate := os.environ.get('PANEL_L8_CANDIDATE'):
    app = Path(candidate).resolve(strict=True)
    stage_source(app, 'l8-kms', app.parent / 'SHA256SUMS')
    if ADAPTIVE:
        supervise_source(app, STAGE / 'l8-kms')
    if DESIGN_PLAN:
        required = ['boot-player', 'hero_tint_worker']
        if (app / 'ui_transition.py').is_file():
            required.append('artifacts/ui_transition.so')
        if (app / 'hero_display.py').is_file():
            required.append('libhero_display.so')
        for name in required:
            executable = app / name
            with executable.open('rb') as binary:
                header = binary.read(20)
            if header[:6] != b'\x7fELF\x01\x01' or header[18:20] != b'\x28\x00':
                raise RuntimeError(f'Design candidate requires ARM ELF for {name}')
            if not name.endswith('.so') and not os.access(executable, os.X_OK):
                raise RuntimeError(f'Design candidate requires executable {name}')
        dirs = ['assets', 'hero', 'boot-assets']
        if 'libhero_display.so' in required:
            dirs.append('status_faces')
            shutil.copy2(app / 'libhero_display.so', STAGE / 'l8-kms')
        for name in dirs:
            shutil.copytree(app / name, STAGE / 'l8-kms' / name)
        shutil.copy2(app / 'boot-player', STAGE / 'l8-kms')
        for name in ('hero_tint_worker', 'artifacts'):
            item = app / name
            if item.is_file():
                shutil.copy2(item, STAGE / 'l8-kms')
            elif item.is_dir():
                shutil.copytree(item, STAGE / 'l8-kms' / name)
        shutil.copyfile(DESIGN_PLAN, STAGE / 'design-plan.txt')
elif kms.is_file():
    stage_source(L8 / 'app', 'l8-kms', L8 / 'SHA256SUMS', kms)
    shutil.copy2(kms, STAGE / 'kms-tune.diff')

for source, dest in (
    (INTEG / 'panel-l8.py', 'panel_l8.py'),
    (INTEG / 'panel-l8-fixture.py', 'panel_l8_fixture.py'),
    (INTEG / 'panel-l8-symbols.py', 'symbols.py'),
    (PERF / 'instant-nav' / 'build/libinstant_fx.so', 'libinstant_fx.so'),
    (PERF / 'fx60-rga' / 'integ/artifacts/ui_transition.so', 'ui_transition.so'),
    (SCRATCH / 'fakemoon_ws.py', 'fakemoon_ws.py'),
    (L8 / 'app' / 'moonwire.py', 'moonwire.py'),
    (PERF / 'print-live' / 'live_fixture.py', 'live_fixture.py'),
    (PERF / 'bench' / 'panel_state.py', 'panel_state.py'),
    (RENDER / 'verify-moon.py', 'verify-moon.py'),
    (RENDER / 'fixture-harness' / 'fakemoon.py', 'fakemoon.py'),
    (RENDER / 'fixture-harness' / 'scenarios.py', 'scenarios.py'),
):
    shutil.copy2(source, TOOLS / dest)

if DESIGN_PLAN:
    if not candidate:
        raise RuntimeError('A sealed design snapshot is required for capture')
    for suffix in ('', '-app', '-fixture'):
        name = f'panel-design{suffix}'
        shutil.copyfile(INTEG / (name + '.py'), TOOLS / (name.replace('-', '_') + '.py'))
    shutil.copyfile(SCRATCH / 'design/tools/r4_fixture.py', TOOLS / 'r4_fixture.py')
    for name in ('abs', 'cover', 'petg', 'plinth'):
        filename = name + '.png'
        shutil.copy2(Path('/home/z/design-host/r5/gcodes') / filename, STAGE / 'gcodes')

if DESIGN_PLAN or TAIL_RECORD:
    tail = (PERF / 'files-fast/panel_tail_stages.py').read_text()
    # The release decoder accepts an admission callback for visible Files work.
    if 'def decode(original, path, identity=None):' in tail:
        tail = replace_once(tail, 'def decode(original, path, identity=None):',
                            'def decode(original, path, identity=None, **kwargs):')
        tail = replace_once(tail, 'return original(path, identity)',
                            'return original(path, identity, **kwargs)')
    (TOOLS / 'panel_tail_stages.py').write_text(tail)

if PERFORMANCE or ADAPTIVE or IDLE_AB or PRODUCTION_RAIL or RELEASE_TABS:
    shutil.copyfile(INTEG / 'panel-performance.py', TOOLS / 'panel_performance.py')
if ADAPTIVE:
    if not DESIGN_PLAN or PERFORMANCE or IDLE_AB:
        raise RuntimeError('The adaptive lease requires a separate integrated display archive')
    shutil.copyfile(INTEG / 'panel-adaptive.py', TOOLS / 'panel_adaptive.py')
    home_reference = Path(os.environ['PANEL_ADAPTIVE_HOME_REFERENCE'])
    shutil.copyfile(home_reference, STAGE / 'deployed-home.json')
    if ADAPTIVE_R3:
        (STAGE / 'adaptive-r3').touch()
        shutil.copyfile(PERF / 'memory/panel-smaps-probe.sh', TOOLS / 'panel-smaps-probe.sh')
    for index in range(144):
        shutil.copyfile(Path('/home/z/design-host/r5/gcodes/plinth.png'),
                        STAGE / 'gcodes' / f'grow-{index:03d}.png')

if ADAPTIVE or PERFORMANCE or PRODUCTION_RAIL or RELEASE_TABS:
    preflight = PERF / 'stockload' / 'retirement/app/reboot_guard.py'
    shutil.copyfile(preflight, TOOLS / 'stock_idle_preflight.py')
if PERFORMANCE or IDLE_AB or RELEASE_TABS:
    if not DESIGN_PLAN:
        raise RuntimeError('The final performance hold requires the integrated display assets')
    shutil.copyfile(PERF / 'fx60-rga/joint-app.py', TOOLS / 'joint-app.py')
    shutil.copyfile(PERF / 'fx60-rga/joint-session.py', TOOLS / 'joint_session.py')
if PRODUCTION_RAIL:
    if not DESIGN_PLAN or PERFORMANCE or ADAPTIVE or IDLE_AB:
        raise RuntimeError('Production transition measurements require a separate design archive')
    (STAGE / 'production-rail').touch()
    shutil.copyfile(INTEG / 'panel-idle-compare.py', TOOLS / 'panel_idle_compare.py')
if RELEASE_TABS:
    if not DESIGN_PLAN or PERFORMANCE or (ADAPTIVE and not COMBINED) or IDLE_AB or PRODUCTION_RAIL:
        raise RuntimeError('The tab hold requires a separate sealed design archive')
    (STAGE / 'release-tabs').touch()
    if LIVE_TABS:
        (STAGE / 'live-tabs').touch()
    if DIRTY_TABS:
        (STAGE / 'dirty-tabs').touch()
    if CADENCE_TABS:
        (STAGE / 'cadence-tabs').touch()
    if COMBINED:
        (STAGE / 'combined-tab-memory').touch()
    shutil.copyfile(INTEG / 'panel-idle-compare.py', TOOLS / 'panel_idle_compare.py')
    audit = INTEG / 'panel-rail-audit.py'
    if MORNING_ART:
        (STAGE / 'morning-art').touch()
        if R5_LATENCY:
            (STAGE / 'r5-latency').touch()
        if os.environ.get('PANEL_NATIVE_CONTROL') == '1':
            (STAGE / 'native-control').touch()
        fx = PERF / 'fx60-rga' / 'dirty-repair'
        subprocess.run(['sha256sum', '-c', 'PATCH-PANEL-RAIL-AUDIT-r4.sha256'],
                       cwd=fx, check=True)
        local_audit = TOOLS / audit.name
        shutil.copy2(audit, local_audit)
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i',
                        fx / 'PATCH-PANEL-RAIL-AUDIT-r4.diff'], cwd=TOOLS, check=True)
        local_audit.rename(TOOLS / 'panel_rail_audit.py')
    else:
        shutil.copyfile(audit, TOOLS / 'panel_rail_audit.py')
if IDLE_AB:
    switch = os.environ.get('PANEL_IDLE_AB_SWITCH', 'adaptive')
    if switch not in ('adaptive', 'printmode', 'cut', 'snapshots'):
        raise RuntimeError(f'Unknown idle A/B layer switch: {switch}')
    (STAGE / 'idle-compare-switch').write_text(switch)
    shutil.copyfile(INTEG / 'panel-idle-compare.py', TOOLS / 'panel_idle_compare.py')

rp = (SCRATCH / 'review' / 'pipeline' / 'rp.py').read_text()
if not rp.endswith('\nmain()\n'):
    raise RuntimeError('rp.py entrypoint changed')
(TOOLS / 'rp.py').write_text(rp.removesuffix('\nmain()\n') + "\nif __name__ == '__main__':\n    main()\n")
detector = (PERF / 'files-fast' / 'panel-measure.py').read_text()
definitions = {fn.name: ast.get_source_segment(detector, fn) for fn in ast.parse(detector).body
               if isinstance(fn, ast.FunctionDef)}
(TOOLS / 'files_detector.py').write_text('\n\n\n'.join(
    definitions[name] for name in ('pixel_strip', 'signatures', 'pager_signature', 'bright')) + '\n')

fbprobe = (RENDER / 'fixture-harness' / 'fbprobe.py').read_text()
fbprobe = replace_once(fbprobe, 'len(cwd.parents) < 3 or cwd.parents[2] != Path("/useremain/tmp")',
                       'len(cwd.parents) < 4 or cwd.parents[3] != Path("/useremain/tmp")')
fbprobe = replace_once(fbprobe, 'track = cwd.parents[1].name', 'track = cwd.parents[2].name')
fbprobe = replace_once(fbprobe, 'Path("app.pid")', 'Path("/tmp/integ/app.pid")')
fbprobe = replace_once(fbprobe, 'Path("/useremain/tmp") / track:', 'cwd.parents[1] / Path("source").read_text().strip():')
fbprobe = replace_once(fbprobe, 'cwd / "app.pid"', '"/tmp/integ/app.pid"')
(TOOLS / 'fbprobe.py').write_text(fbprobe)

exercise = (RENDER / 'exercise.py').read_text()
start = exercise.index("    Path('break-settings').touch()")
stop = exercise.index('    posts = Counter', start)
exercise = exercise[:start] + exercise[stop:]
exercise = exercise.replace("'Tune stays open', 'print', 'Speed 125%'", "'Tune stays open', 'print', 'Print speed', 'Speed 100%'")
exercise = replace_once(exercise, "expect('latest values while dimmed', 'home', 'Nozzle 37°', dimmed=True)",
                        "expect('latest state while dimmed', 'home', 'Nozzle 59°', dimmed=True, nozzle=37)")
exercise = exercise.replace('(276, 85)', '(244, 88)')
exercise = replace_once(exercise, '''    with open('/dev/fb0', 'rb') as device, mmap.mmap(device.fileno(), size, access=mmap.ACCESS_READ) as pixels:
        Path(name + '.bgra.z').write_bytes(zlib.compress(pixels[:], 1))''', '''    from panel_l8 import ActiveDrm
    drm = ActiveDrm()
    try:
        Path(name + '.bgra.z').write_bytes(zlib.compress(drm._map(drm.current())[:size], 1))
    finally:
        for mapped in drm.maps.values():
            mapped.close()
        __import__('os').close(drm.fd)''')
exercise = replace_once(exercise, "if __name__ == '__main__':\n    parser = argparse.ArgumentParser()",
                        'def main():\n    parser = argparse.ArgumentParser()')
exercise += "\n\nif __name__ == '__main__':\n    main()\n"
(TOOLS / 'exercise.py').write_text(exercise)

probe = (RENDER / 'probe.py').read_text()
probe = replace_once(probe, 'import os\n', 'import os\nimport signal\n')
probe = replace_once(probe, "Path(os.environ['KOBRA_APP_PID_PATH']).parent", "Path(os.environ['KOBRA_BENCH_RUN'])")
probe = replace_once(probe, 'import moon\n', "import moon\n\nsignal.signal(signal.SIGTERM, main.stop_requested)\n"
                     "Path('/proc/self/oom_score_adj').write_text('250')\n")
probe = replace_once(probe, '        self.probing = True\n', '''        self.probing = True
        self._panel_timer = lv.timer_create(self.panel_requests, 60, None)

    def panel_requests(self, _):
        if (SESSION / 'force-dim').exists():
            self.tick()
        if (SESSION / 'observe').exists():
            self.observe()
''')
probe = replace_once(probe, '        super().tick()\n', '        deadline = super().tick()\n')
probe = replace_once(probe, '                self.observe()\n\n    @staticmethod',
                     '                self.observe()\n        return deadline\n\n    @staticmethod')
probe = replace_once(probe, '''        if token.startswith('capture:'):
            lv.refr_now(self.disp)''', '''        pipeline = self.display_pipeline
        if token.startswith('capture:'):
            lv.refr_now(self.disp)
        pipeline.present()
        scanout = pipeline.scanout
        device = scanout._device
        fb_id = device.read_crtc(device.original.crtc_id).buffer_id
        owned = {page.fb_id for page, _ in scanout._pages}
        owned.update(snapshot.page.fb_id for snapshot in getattr(scanout, '_snapshots', ()))
        if fb_id not in owned:
            raise RuntimeError(f'Incorrect scanned-out framebuffer {fb_id}: {owned}')''')
probe = replace_once(probe, 'result = dict(token=token,',
                     "result = dict(kms_framebuffer=fb_id, token=token, nozzle=(self.st().get('extruder') or {}).get('temperature'),")
(TOOLS / 'probe.py').write_text(probe)


def chunk(tag, body):
    return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body))


for index in range(12):
    bright = (170 + index * 6, 240 - index * 5, 105 + index * 9)
    row = b'\0' + bytes(bright) * 256
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 256, 256, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(row * 256)) + chunk(b'IEND', b'')
    (STAGE / 'gcodes' / f'plate-{index:02d}.png').write_bytes(png)

compile_tree()
