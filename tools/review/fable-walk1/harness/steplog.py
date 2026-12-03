"""Turn the driver logs into the Markdown step tables (work/steplog.md)."""
import re
R = '/home/z/kobra/scratch/review/fable-walk1/'
CHROME = {'Home', 'Filament', 'Files', 'Controls', 'Settings', 'Light'}
out = []
for j in ('j1', 'j2', 'j3', 'j4', 'j5', 'j6'):
    out.append('\n<!-- %s -->\n| Step | What the owner did / what happened | Printer received | On screen (text, chrome removed) |\n|---|---|---|---|' % j)
    step = None
    def flush():
        if step:
            seen = ' · '.join(step['labels'])
            if len(seen) > 230:
                seen = seen[:228] + '…'
            out.append('| [%s](%s.png) | %s | %s | %s |' % (step['name'], step['name'], step['note'], '<br>'.join(step['posts']) or '', seen))
    for line in open(R + 'log-%s.txt' % j, encoding='utf-8'):
        m = re.match(r'== (step-\d+)  (.*)', line)
        if m:
            flush()
            step = {'name': m[1], 'note': m[2].strip(), 'posts': [], 'labels': []}
        elif step and 'PRINTER GOT: ' in line:
            step['posts'].append('`' + line.split('PRINTER GOT: ')[1].strip().replace('POST /printer/gcode/script ', '') + '`')
        elif step and line.strip().startswith('APP: '):
            step['posts'].append('*' + line.strip()[5:] + '*')
        elif step and re.match(r'      \[ *\d+, *\d+\] ', line):
            x = int(line[7:10]); text = line[16:].strip()
            if x == 8 or text in CHROME or re.fullmatch(r'\d+:\d\d [AP]M', text):
                continue
            step['labels'].append(text.replace('|', '/'))
    flush()
open(R + 'work/steplog.md', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print(len(out), 'lines')
