import json,sys
d=json.load(open(sys.argv[1]))
lo,hi=float(sys.argv[2]),float(sys.argv[3])
for e in d['events']:
    if lo<=e[0]<=hi and e[1]!='animation-change': print(json.dumps(e)[:170])
print('posts:',d.get('post_log'))
