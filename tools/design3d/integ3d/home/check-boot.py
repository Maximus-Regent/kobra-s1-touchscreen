"""Run the boot team's pixel and KMS checks against the retained Home adapter."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

from PIL import Image

from hero_layout import HOME_HERO_RECT


home = Path(__file__).resolve().parent
track = home.parents[1]
workspace = track.parents[1]
upstream = track.parent / 'perf/bootscreen'
pack = Path(os.environ.get('KOBRA_BOOT_CHECK_PACK', workspace / 'project/model3d/device/kobra_printer')).resolve()
manifest = json.loads((pack / 'manifest.json').read_text(encoding='utf-8'))
fixture = Path(os.environ.get('KOBRA_BOOT_CHECK_OUT', home / 'checks' / 'boot-team' / manifest['pack_id'][:8]))
preview = fixture / 'preview'
preview.mkdir(parents=True, exist_ok=True)
assets = fixture / 'packed-assets'
assets.mkdir(exist_ok=True)
for item in (upstream / 'assets').iterdir():
    if item.name not in ('hero.raw', 'hero.index') and not (assets / item.name).exists():
        (assets / item.name).symlink_to(item)
sys.path.insert(0, str(upstream))
builder = runpy.run_path(str(upstream / 'build_frames.py'))
sys.path.pop(0)
images, digests, identity, full = builder['load_frames'](pack, False)
assert full and identity == manifest['pack_id']
with (assets / 'hero.raw').open('wb') as output:
    for frame in images:
        output.write(builder['scanout'](frame))
(assets / 'hero.index').write_text(f'v1 {len(images)} 1 {identity}\n' + '\n'.join(digests) + '\n', encoding='ascii')
shutil.copyfile(upstream / 'PATCH-INTEG-REBASE.diff', fixture / 'PATCH-INTEG-REBASE.diff')
shutil.copyfile(upstream / 'preview/06-status.lvraw', preview / '06-status.lvraw')
index = int((upstream / 'preview/06-frame.txt').read_text().split()[0])
with Image.open(upstream / 'preview/06-player-handoff.png') as old:
    reference = old.convert('RGB')
    reference.paste(images[index], HOME_HERO_RECT[:2])
    reference.save(preview / '06-player-handoff.png')
digest = digests[index]
(preview / '06-frame.txt').write_text(f"{index} {manifest['pack_id']} {digest}\n", encoding='ascii')
print(f"Host boot fixture pack {manifest['pack_id']} f{index:03d} {digest}", flush=True)


def change(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


# The boot team's capture entry point runs check-retained.py against frozen
# integration builds. Run that suite with its scratch and captures in our tree.
source = (upstream / 'check-retained.py').read_text()
source = change(source, 'ROOT = HERE.parents[2]', f'ROOT = Path({str(workspace)!r})')
source = change(source, "ROOT / 'project/model3d/device/kobra_printer'", f'Path({str(pack)!r})')
source = change(source, "(path / 'boot-assets').symlink_to(HERE / 'assets'",
                "(path / 'boot-assets').symlink_to(HERE / 'packed-assets'")
source = change(source, "prefix='boot-supervisor-'", "prefix='boot-supervisor-', dir=HERE")
source = change(source, "prefix='boot-rebase-'", "prefix='boot-rebase-', dir=HERE")
source = change(source, '        pump(.95)\n', '''        deadline = time.monotonic() + 3
        while len(presented) < 3 and time.monotonic() < deadline:
            pump(.013)
''')
source = change(source, 'for offset in (1, 2, 3)], presented',
                'for offset in (1, 2, 3)], (presented, hero.phase, hero.frame, hero.motion, app.view)')
source = change(source, '''        pump(.14)
        assert app.hero3d.boot_frozen and reveal.fade_status is not None
        mid_fade = framebuffer()
        changed = ImageChops.difference(reference, mid_fade)
''', '''        track = main.MOTION.tracks[reveal.fade_status._pointer]
        assert track[0] is not None
        track[3](.5)
        assert app.hero3d.boot_frozen and reveal.fade_status is not None
        mid_fade = framebuffer()
        changed = ImageChops.difference(reference, mid_fade)
''')
source = change(source, '        pump(.10)\n', '        main.MOTION.step(None)\n')
(fixture / 'check-retained.py').write_text(source)

env = dict(os.environ, KOBRA_MOONRAKER='http://127.0.0.1:1', PYTHONDONTWRITEBYTECODE='1')
env.pop('KOBRA_HERO_INTRO', None)
env.pop('KOBRA_HERO_DIR', None)
subprocess.run([sys.executable, str(fixture / 'check-retained.py'), *sys.argv[1:]], check=True, env=env)
