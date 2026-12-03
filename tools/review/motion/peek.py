import json,sys
d=json.load(open(sys.argv[1]))
print(type(d), list(d.keys()) if isinstance(d,dict) else len(d))
for k,v in d.items():
  if isinstance(v,list): print(k,len(v), json.dumps(v[:4])[:900])
  else: print(k, json.dumps(v)[:600])
