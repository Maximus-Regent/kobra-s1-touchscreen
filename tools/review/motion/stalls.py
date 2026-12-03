import json,sys,glob
for p in sorted(glob.glob('/home/z/kobra/scratch/review/motion/evidence/r2/*/probe.json')):
    d=json.load(open(p)); ev=d['events']
    h=[e[2] for e in ev if e[1]=='handler' and e[0]>4000]
    o=[e[2] for e in ev if e[1]=='oversleep' and e[0]>4000]
    g=[e for e in ev if e[1]=='gc']
    r=[(round(e[0]),round(e[2]),e[3][1]) for e in ev if e[1]=='render']
    end=ev[-1][0]
    print(p.split('/')[-2], 'cpu_ms',d['cpu_ms'],'handler>40ms after 4s: n=%d sum=%.0f'%(len(h),sum(h)),'oversleep>20ms: n=%d sum=%.0f'%(len(o),sum(o)),'gc>=5ms',len(g),'renders',r[:6])
