"""Turn the driver logs into the Markdown step tables (STEPLOG.md)."""
import re
R = '/home/z/kobra/scratch/review/fable-walk3/'
CHROME = {'Home', 'Filament', 'Files', 'Controls', 'Settings'}
TITLES = [('j1', 'Journey 1: first boot, Wi-Fi wait, Home'), ('j2', 'Journey 2: start a print, pause, resume, tune, go Home, cancel'),
          ('j3', 'Journey 3: filament load, colour on Home, unload, runout'), ('j4', 'Journey 4: controls'),
          ('j5', 'Journey 5: settings'), ('j6', 'Journey 6: failures and Done'),
          ('j7', 'Journey 7 (new): runout recovery from start to finish'),
          ('j8', 'Journey 8 (new): Start screen colour match'),
          ('j9r', 'Journey 9 (new): Home in every state, Red loaded'), ('j9b', 'Journey 9: Home in every state, Blue loaded'),
          ('j9w', 'Journey 9: Home in every state, White loaded'), ('j9k', 'Journey 9: Home, Black loaded (short)'),
          ('j10', 'Journey 10 (new): touching the printer picture'),
          ('j11', 'Journey 11: holds for Delete and for a wrong-material start'), ('j12', 'Journey 12 (round 3): Resume after a runout, with command counts'), ('j13', 'Journey 13 (round 3): hunting for new problems from the fixes'), ('j14', 'Journey 14 (round 3): Home wording through a whole load')]
out = ['# Step-by-step log (fable-walk3)', '',
       'What the owner did, what the fake printer received, and the text on screen (rail and clock removed). '
       'Step numbers for journeys 1 to 6 match round 1, so `../fable-walk1/step-NN.png` is the "before" picture.', '']
for j, title in TITLES:
    out.append('\n## %s\n\n| Step | What the owner did / what happened | Printer received | On screen (text, chrome removed) |\n|---|---|---|---|' % title)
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
            step = {'name': m[1], 'note': m[2].strip().replace('|', '/'), 'posts': [], 'labels': []}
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
open(R + 'STEPLOG.md', 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
print(len(out), 'lines')
