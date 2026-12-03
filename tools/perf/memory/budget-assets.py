"""Account for the pixel banks requested by the integrated asset packs."""
import json
from pathlib import Path
import sys


app = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(app))
from ace_widget import _Pack, HEIGHT, STRIDE
from hero3d import _Assets

hero = _Assets(app / 'hero' / 'kobra_printer')
layers = hero.layer_sizes
encoded_capacity = max(hero.encoded_size, hero.size + 4096) if hero.identity and hero.compressed else hero.encoded_size
ace = _Pack(app / 'assets' / 'ace')
x, y, right, bottom = ace.overlay_bounds if hasattr(ace, 'overlay_bounds') else (0, 0, STRIDE // 4, HEIGHT)
print(json.dumps({
    'hero': dict(angles=hero.count, width=hero.width, height=hero.height, base_per_bank=hero.size,
                 layer_per_bank=layers, alpha=layers[1] // 4, compressed_input=encoded_capacity,
                 total=2 * (hero.size + sum(layers)) + layers[1] // 4 + encoded_capacity),
    'ace': dict(frame=STRIDE * HEIGHT, pristine=(right - x) * (bottom - y) * 4,
                masks=sum(entry[3] * entry[4] for entry in (*ace.spools.values(), *ace.leds.values())))
}))
