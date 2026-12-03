import json,sys
# For each hold animation ('down'), list paint gaps of its changes, and events in the biggest gap
for path in sys.argv[1:]:
    ev=json.load(open(path))['events']
    print('==',path.split('evidence/')[-1])
    anims=[e for e in ev if e[1]=='animation' and e[3]=='down']
    for a in anims:
        ident=a[2]
        ch=[e[0] for e in ev if e[1]=='animation-change' and e[2]==ident]
        end=[e[0] for e in ev if e[1]=='animation-end' and e[2]==ident]
        gaps=[(b-a_,a_) for a_,b in zip(ch,ch[1:])]
        gaps.sort(reverse=True)
        print(' hold id',ident,'start %.0f'%a[0],'changes',len(ch),'top gaps',[('%.0f@%.0f'%g) for g in gaps[:3]])
        if gaps and gaps[0][0]>100:
            g,t=gaps[0]
            for e in ev:
                if t-5<=e[0]<=t+g+5 and e[1]!='animation-change':
                    print('    ',json.dumps(e)[:160])
