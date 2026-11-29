import numpy as np
from bed2 import *
fx=fx_all(); evs=events()
bars=base_bars(); M,bed=synth(bars)
# C1: insert copy of bar 9 after bar 9
b1=bars[:10]+[bars[9]]+bars[10:]
M1,bed1=synth(b1)
print('C1 len',len(bed1),len(bed1)//1600)
print('C1 unchanged [0,960000):',np.array_equal(bed1[:960000],bed[:960000]))
# find first n0 from which bed1[n]==bed[n-96000] for all n>=n0
d=np.any(bed1[96000:]!=bed,axis=1); last=np.nonzero(d)[0].max()+96000
print('C1 last differing sample vs shift:',last,'-> pure shift from',last+1)
print('C1 seam differs vs shift on [960000,979200)?',np.any(bed1[960000:979200]!=bed[864000:883200]))
ex=np.abs(bed1[979200:]-bed[883200:]).max(); print('C1 max |diff| from 979200',ex)
ev1=[(i,f+(60 if f>=600 else 0),st+(96000 if f>=600 else 0),s,l) for i,f,st,s,l in evs]
m1=mix(bed1,ev1,fx); m0=mix(bed,evs,fx)
print('C1 mix unchanged <960000',np.array_equal(m1[:960000],m0[:960000]),' shift >=979200',np.array_equal(m1[979200:],m0[883200:]))
seg=np.abs(m1[2210*1600:2235*1600]); print('C1 riser peak',2210*1600+np.unravel_index(seg.argmax(),seg.shape)[0])
# C5 on base: splice
def c5(bed,M,nbar34,shift_frames):
    n4=96000*nbar34+96000; src=n4-24000
    nb=np.concatenate([bed[:n4], M[src+(np.arange(24000)%750)], bed[n4:]],0)
    return nb
bed5=c5(bed,M,34,0)
ev5=[]
for i,f,st,s,l in evs:
    if i=='s8.riser': st+=24000
    elif f>=2160: f+=15; st+=24000
    ev5.append((i,f,st,s,l))
m5=mix(bed5,ev5,fx)
print('C5 len frames',len(bed5)//1600)
seg=np.abs(m5[2150*1600:2190*1600]); j=np.unravel_index(seg.argmax(),seg.shape)[0]; print('C5 max 2150-2189',seg.max(),'at',2150*1600+j)
r_end=3384385+96000-1; print('C5 riser last sample',r_end,'silence to cursor 3504000:',np.abs(m5[r_end+1:3504000]).max())
print('C5 shift from 3384000 equal',np.array_equal(m5[3384000:], m0[3360000:]) , 'except riser? diff',np.abs(m5[3384000:]-m0[3360000:]).max())
# C5 after C1
bed15=c5(bed1,M1,35,0)
ev15=[]
for i,f,st,s,l in ev1:
    if i=='s8.riser': st+=24000
    elif f>=2220: f+=15; st+=24000
    ev15.append((i,f,st,s,l))
m15=mix(bed15,ev15,fx)
print('C1+C5 frames',len(bed15)//1600)
seg=np.abs(m15[2210*1600:2250*1600]); j=np.unravel_index(seg.argmax(),seg.shape)[0]; print('C1+C5 max 2210-2249',seg.max(),'at',2210*1600+j)
print('C1+C5 silence',np.abs(m15[3480385+96000:3504000+96000]).max())
# riser start check
print([e for e in ev15 if e[0] in('s8.riser','s8.cursor','s8.b18')])
