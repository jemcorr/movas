import csv,io,re
src=open('/Users/eduardocorrea/git/movas/docs/bench/film-tricky.md').read()
blk=re.search(r'```csv[^\n]*\n(id,scene,first.*?)```',src,re.S).group(1)
rows=list(csv.DictReader(io.StringIO(blk)))
EX={'s4.eq','s4.va','s4.vb','s4.vsum','s4.vcar','s5.count','s8.hex','s8.type'}
P=[60,135,205,247,300,450,608,700,728,847,869,1040,1149,1300,1380,1446,1635,1700,1747,1880,2045,2150,2290,2420]
w=c=both=0; inc=[]
for r in rows:
    if r['id'] in EX: continue
    wt=r['font'].split('/')[0]; cw = wt!='600'; cc=True
    inc.append(r['id']); 
    if cw and cc: both+=1
    elif cw: w+=1
    else: c+=1
    print(r['id'],r['font'],r['colour'],'weight' if cw else '', 'colour')
print('included',len(inc),'weight only',w,'colour only',c,'both',both)
for f in P:
    vis=[r['id'] for r in rows if r['id'] in inc and int(r['first'])<=f<=int(r['last'])]
    print(f,vis)
