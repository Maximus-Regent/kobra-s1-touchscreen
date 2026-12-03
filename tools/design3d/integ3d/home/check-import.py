"""Time the adapter import and first constructor in fresh host Python processes."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys


home = Path(__file__).resolve().parent
track = home.parents[1]
stack = track.parent / 'integ/stack/L8-pre-kms/app'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('pack', nargs='?', type=Path, default=track.parents[1] / 'project/model3d/device/kobra_printer')
parser.add_argument('out_dir', nargs='?', type=Path, default=home / 'checks')
args = parser.parse_args()
pack = args.pack.resolve()
sys.path.insert(0, str(track / 'perf'))
from cold_profile import evict_rest_data


program = '''
import json
import sys
from time import perf_counter_ns

sys.path[:0] = sys.argv[1:]
import lvgl as lv
import ui_motion
from cold_profile import ColdProfile

lv.init()
display = lv.display_create(800, 480)
start = perf_counter_ns()
import hero3d
import_ms = (perf_counter_ns() - start) / 1e6

def widget_event(obj, fn, code):
    if '_callbacks' not in vars(obj):
        obj._callbacks = {}
    obj.add_event_cb(fn, code, None)

def delete_widgets(obj):
    obj.delete()

profile = ColdProfile(hero3d)
with profile.measure('init'):
    hero = hero3d.Hero3D('.', display, None, lambda: True, lambda: False, lambda: False,
                       widget_event=widget_event, delete_widgets=delete_widgets)
with profile.measure('attach'):
    assert hero.attach_home(lv.obj(None))
print(json.dumps(dict(import_ms=import_ms, **profile.samples)))
'''

env = dict(os.environ, KOBRA_HERO_DIR=str(pack))
env.pop('KOBRA_HERO_INTRO', None)
trials = []
for _ in range(10):
    evict_rest_data(pack)
    cmd = [sys.executable, '-I', '-B', '-c', program, str(home), str(stack), str(track / 'perf'),
           '/home/z/design-host/pylv']
    outcome = subprocess.run(cmd, env=env, check=True, text=True, stdout=subprocess.PIPE)
    trials.append(json.loads(outcome.stdout))

summary = {'samples': len(trials), 'import_ms': round(median(t['import_ms'] for t in trials), 3)}
for phase in ('init', 'attach'):
    summary[phase] = {name: round(median(t[phase][name] for t in trials), 3)
                      for name in trials[0][phase] if name not in ('rest', 'file_reads')}
output = args.out_dir / 'cold-import.json'
output.parent.mkdir(parents=True, exist_ok=True)
pack_id = json.loads((pack / 'manifest.json').read_text())['pack_id']
output.write_text(json.dumps(dict(pack_id=pack_id, summary=summary, samples=trials), indent=2) + '\n')
print(json.dumps(summary, indent=2))
