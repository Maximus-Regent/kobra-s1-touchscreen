# Flags old-API calls left in the prototype: text(p,s,x,y,<int size>,...), icon(p,<int>...), button(size=...),
# font(<n>) outside the T table, unknown type tokens, unknown icon names.
import ast, json, sys
src = open(sys.argv[1]).read()
tree = ast.parse(src)
T = {'hero', 'display', 'headline', 'title', 'body_s', 'body', 'label', 'caption'}
ns = {}
exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.Assign) and any(
    isinstance(t, ast.Name) and t.id in ('IC',) for t in n.targets)], []), 'x', 'exec'), ns)
IC = ns['IC']
pack = json.load(open(sys.argv[2]))
keys = {k.rsplit('_', 1)[0] for k in pack}
bad = 0
for n in ast.walk(tree):
    if not isinstance(n, ast.Call) or not isinstance(n.func, ast.Name):
        continue
    f = n.func.id
    a = n.args
    def say(m):
        global bad
        bad += 1
        print('%d: %s: %s' % (n.lineno, f, m))
    if f in ('text', 'wrap') and len(a) >= 5:
        if isinstance(a[4], ast.Constant) and not (isinstance(a[4].value, str) and a[4].value in T):
            say('type token %r' % (a[4].value,))
    if f == 'text' and len(a) < 5 and not any(k.arg == 't' for k in n.keywords):
        pass  # default caption
    if f == 'icon' and len(a) >= 2:
        if isinstance(a[1], ast.Constant):
            nm = IC.get(a[1].value, a[1].value)
            if nm not in keys:
                say('icon %r not in pack' % a[1].value)
            if len(a) >= 5 and isinstance(a[4], ast.Constant) and '%s_%d' % (nm, a[4].value) not in pack:
                say('icon %s size %s not in pack' % (nm, a[4].value))
        elif isinstance(a[1], ast.Subscript):
            say('icon IC[...]')
    if f in ('button', 'pill'):
        for k in n.keywords:
            if k.arg == 'size':
                say('size= kw')
        icarg = a[7] if f == 'button' and len(a) > 7 else (a[5] if f == 'pill' and len(a) > 5 else None)
        for k in n.keywords:
            if k.arg == 'ic':
                icarg = k.value
        if isinstance(icarg, ast.Subscript):
            say('IC[...] icon')
        if isinstance(icarg, ast.Constant) and isinstance(icarg.value, str):
            if IC.get(icarg.value, icarg.value) not in keys:
                say('icon %r not in pack' % icarg.value)
        if f == 'button' and len(a) > 6 and isinstance(a[6], ast.Constant) and a[6].value not in (
                'pri', 'n', 's2', 'dng', 'busy', 'dim'):
            say('kind %r' % a[6].value)
        for k in n.keywords:
            if k.arg == 't' and isinstance(k.value, ast.Constant) and k.value.value not in T:
                say('t=%r' % k.value.value)
    if f == 'font' and a and isinstance(a[0], ast.Constant):
        say('font(%r) literal' % a[0].value)
    if f == 'box':
        for k in n.keywords:
            if k.arg in ('bg', 'border', 'outline') and isinstance(k.value, ast.Constant):
                say('hex literal %s=%06x' % (k.arg, k.value.value))
print('issues:', bad)
sys.exit(bool(bad))
