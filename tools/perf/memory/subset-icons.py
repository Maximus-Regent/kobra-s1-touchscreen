"""Build a Material Icons font containing every icon declared in the app."""
import ast
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

app, original, output = map(Path, sys.argv[1:])
decl = next(node.value for node in ast.parse(app.read_text(encoding='utf-8')).body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == 'IC' for target in node.targets))
icons = {ast.literal_eval(kwarg.value) for kwarg in decl.keywords}
options = subset.Options()
options.layout_features = ['*']
options.name_IDs = ['*']
font = TTFont(original)
before = font.getBestCmap()
missing = icons - before.keys()
if missing:
    raise ValueError(f'Original font lacks {missing}')
subsetter = subset.Subsetter(options=options)
subsetter.populate(unicodes=icons)
subsetter.subset(font)
assert font.getBestCmap().keys() == icons
output.parent.mkdir(parents=True, exist_ok=True)
font.save(output)
print(f'{len(icons)} icons: {original.stat().st_size} B -> {output.stat().st_size} B')
