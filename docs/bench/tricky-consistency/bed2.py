# Bed and mix after the relative-time restatement (pad phase on note time, local noise index,
# stutter and fade relative to their bars, bitcrush via frac). float64.
import numpy as np, sys, csv, io, re, subprocess
from scipy.io import wavfile
np.seterr(over='ignore')
SR=48000
OUT='/private/tmp/claude-501/-Users-eduardocorrea-git-movas/bdd52065-fd88-4651-a0ee-c3b07fced245/scratchpad/fixes/'
def h32(x):
    x=x.astype(np.uint32)
    x^=x>>np.uint32(16); x=(x*np.uint32(0x7FEB352D)).astype(np.uint32)
    x^=x>>np.uint32(15); x=(x*np.uint32(0x846CA68B)).astype(np.uint32)
    x^=x>>np.uint32(16); return x
def u32(n): return (np.asarray(n,dtype=np.int64)&0xFFFFFFFF).astype(np.uint32)
def nzL(n): return 2*(h32(u32(n)^np.uint32(0x9E3779B9)).astype(np.float64)/4294967296)-1
def nzR(n): return 2*(h32(u32(n)^np.uint32(0x85EBCA6B)).astype(np.float64)/4294967296)-1
def ss(e0,e1,x):
    t=np.clip((x-e0)/(e1-e0),0,1); return t*t*(3-2*t)
freq=lambda m:440*2**((m-69)/12)
chords={0:([57,60,64],45,[69,72,76,81]),1:([57,60,65],41,[69,72,77,81]),2:([55,60,64],48,[67,72,76,79]),3:([55,59,62],43,[67,71,74,79])}
ROWS=[((0,1),'intro',(1.0,0,0,0,0,0,0)),((2,3),'intro_arp',(1.0,0,0.6,0,0,0,0)),((4,5),'driveA',(0.8,1,0.8,1,0,1,0)),((6,9),'drive',(0.8,1,0.8,1,1,1,0)),((10,11),'break',(1.0,0,0.5,0,0,0,1)),((12,28),'full',(0.8,1,0.8,1,1,1,0)),((29,33),'dream',(1.0,1,1.0,1,1,1,0)),((34,34),'stutter',(0.8,1,0.8,1,1,1,0)),((35,37),'mute',(0,)*7),((38,39),'boot',(0.9,0,0,0,0,0,0)),((40,43),'full',(0.8,1,0.8,1,1,1,0)),((44,44),'outro',(1.0,0,0,0,0,0,0))]
def base_bars():
    bars=[]
    for (a,b),name,v in ROWS:
        for bb in range(a,b+1): bars.append((name,v,bb%4))
    return bars
def synth(bars):
    NB=len(bars); NS=96000*NB
    n=np.arange(NS,dtype=np.int64); bar=n//96000
    Kbar=np.array([v[3] for _,v,_ in bars])
    tk=(n-(n//24000)*24000)/SR
    duck=np.where(Kbar[bar]>0,1-0.6*np.exp(-tk/0.10),1.0)
    ML=np.zeros(NS); MR=np.zeros(NS)
    def win(n0,ln): return slice(n0,min(NS,n0+ln))
    for b,(name,(P,B,A,K,S,H,H16),ch) in enumerate(bars):
        pad,bass,arp=chords[ch]
        if P>0:
            n0=96000*b; s=win(n0,115200); tl=(n[s]-n0)/SR
            env=ss(0,0.30,tl)*(1-ss(2.0,2.4,tl))
            for m in pad:
                f=freq(m)
                ML[s]+=0.060*P*env*duck[s]*(np.sin(2*np.pi*0.997*f*tl)+0.25*np.sin(2*np.pi*2*f*tl)+0.08*np.sin(2*np.pi*3*f*tl))
                MR[s]+=0.060*P*env*duck[s]*(np.sin(2*np.pi*1.003*f*tl)+0.25*np.sin(2*np.pi*2*f*tl+0.5)+0.08*np.sin(2*np.pi*3*f*tl+1.0))
        if B>0:
            for e in range(8):
                n0=96000*b+12000*e; s=win(n0,12000); tl=(n[s]-n0)/SR
                f=freq(bass+[0,0,12,0,0,12,0,12][e])
                env=np.minimum(1,tl/0.003)*np.exp(-tl/0.16)*(1-ss(0.19,0.25,tl))
                v=0.11*B*env*duck[s]*sum(np.sin(2*np.pi*h*f*tl)/h for h in range(1,7))
                ML[s]+=v; MR[s]+=v
        if A>0:
            for k in range(16):
                n0=96000*b+6000*k; s=win(n0,14400); tl=(n[s]-n0)/SR
                f=freq(arp[[0,1,2,3,2,1,2,3,0,1,2,3,2,3,2,1][k]])
                env=np.minimum(1,tl/0.002)*np.exp(-tl/0.09)
                v=0.050*A*duck[s]*env*(np.sin(2*np.pi*f*tl)+0.3*np.sin(2*np.pi*2*f*tl)*np.exp(-tl/0.03))
                gL,gR=(1.0,0.55) if k%2==0 else (0.55,1.0)
                ML[s]+=gL*v; MR[s]+=gR*v
        if K>0:
            for q in range(4):
                n0=96000*b+24000*q; s=win(n0,21600); tl=(n[s]-n0)/SR
                v=0.40*K*np.sin(2*np.pi*(48*tl+3.6*(1-np.exp(-tl/0.03))))*np.exp(-tl/0.22)*(1-ss(0.38,0.45,tl))
                ML[s]+=v; MR[s]+=v
        if S>0:
            for q in (1,3):
                n0=96000*b+24000*q; s=win(n0,12000); r=n[s]-n0; tl=r/SR
                g=0.16*S*(1-ss(0.20,0.25,tl)); tone=0.45*np.sin(2*np.pi*185*tl)*np.exp(-tl/0.04)
                ML[s]+=g*(0.55*nzL(r)*np.exp(-tl/0.06)+tone); MR[s]+=g*(0.55*nzR(r)*np.exp(-tl/0.06)+tone)
        ks=[]
        if H==1: ks=[(k,1.0) for k in (2,6,10,14)]
        if H16==1: ks=[(k,1.0 if k%4==2 else 0.6) for k in range(16)]
        for k,amp in ks:
            n0=96000*b+6000*k; s=win(n0,2400); r=n[s]-n0; tl=r/SR
            e=0.10*0.5*amp*np.exp(-tl/0.012)
            ML[s]+=e*(nzL(r)-nzL(r-1)); MR[s]+=e*(nzR(r)-nzR(r-1))
    M=np.stack([ML,MR],1)
    bed=M.copy()
    bs=[i for i,(nm,_,_) in enumerate(bars) if nm=='stutter'][0]
    for q,Lam in ((1,6000),(2,3000),(3,1500)):
        nq=96000*bs+24000*q; s=slice(nq,nq+24000); idx=nq+((n[s]-nq)%Lam)
        bed[s]=M[idx]
    bo=[i for i,(nm,_,_) in enumerate(bars) if nm=='outro'][-1]
    bed*= (1-ss(96000*bo,96000*bo+96000,n.astype(np.float64)))[:,None]
    return M,bed
def fx_all():
    fx={}
    r=np.arange(144000); tt=r/SR
    x=sum(a*(np.sin(2*np.pi*freq(m)*tt)*np.exp(-tt/1.2)+0.2*np.sin(2*np.pi*2.76*freq(m)*tt)*np.exp(-tt/0.3)) for m,a in ((48,1.0),(55,0.7),(60,0.6),(64,0.5),(67,0.4)))
    x=(1/3.2)*np.minimum(1,tt/0.005)*x; fx['chime']=np.stack([x,x],1)
    r=np.arange(25600); j=r//1600; fj=1760*2.0**(-j/4); ph=(fj*r)/48000; fr=ph-np.floor(ph)
    x=0.5*np.where(fr<0.5,1.0,-1.0)*(1-r/25600); fx['bitcrush']=np.stack([x,x],1)
    old=0.5*np.sign(np.sin(2*np.pi*fj*(r/SR)))*(1-r/25600)
    fx['_bitdiff']=int(np.sum(np.abs(old-x)>1e-12))
    r=np.arange(2880); tt=r/SR
    fx['burst']=np.stack([0.8*nzL(r)*np.exp(-tt/0.02),0.8*nzR(r)*np.exp(-tt/0.02)],1)
    A='/Users/eduardocorrea/git/movas/bench/assets/sfx/'
    for nm in ['pop','tick','click_a','click_b','impact','end_hit','whoosh','riser']:
        sr,d=wavfile.read(A+nm+'.wav'); fx[nm]=d.astype(np.float64)/32768
    return fx
def events():
    src=open('/Users/eduardocorrea/git/movas/docs/bench/film-tricky.md').read()
    blk=re.search(r'```csv[^\n]*\nid,frame,start(.*?)```',src,re.S).group(0)
    blk=blk.split('\n',1)[1].rsplit('```',1)[0]
    return [(r['id'],int(r['frame']),int(r['start']),r['sound'],float(r['level'])) for r in csv.DictReader(io.StringIO(blk))]
def mix(bed,evs,fx):
    NS=len(bed); m=bed*0.44
    for _,_,st,snd,lv in evs:
        x=fx[snd]*lv; e=min(NS,st+len(x)); m[st:e]+=x[:e-st]
    return m
def loud(m,name):
    p=OUT+name+'.wav'; wavfile.write(p,SR,m.astype(np.float32))
    o=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',p,'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr
    I=re.findall(r'I:\s+(-?[\d.]+) LUFS',o)[-1]; P=re.findall(r'Peak:\s+(-?[\d.]+) dBFS',o)[-1]; return I,P
if __name__=='__main__':
    fx=fx_all(); print('bitcrush samples changed vs float sign(sin):',fx['_bitdiff'])
    bars=base_bars(); M,bed=synth(bars)
    print('bed peak',np.abs(bed).max())
    nz=np.nonzero(np.abs(bed[3360000:3648000]).max(1))[0]; print('bed last nonzero after 3360000:',3360000+nz.max(), 'zero to 3647999:',np.abs(bed[3360000+nz.max()+1:3648000]).max())
    evs=events(); m=mix(bed,evs,fx)
    i=np.unravel_index(np.abs(m).argmax(),m.shape); print('mix peak',np.abs(m).max(),'at',i[0],'frame',i[0]//1600)
    seg=np.abs(m[2150*1600:2175*1600]); j=np.unravel_index(seg.argmax(),seg.shape); print('max 2150-2174',seg.max(),'at',2150*1600+j[0])
    print('silence 3456385..3479999',np.abs(m[3456385:3480000]).max())
    print('loudness',loud(m,'mix_base'))
    np.save(OUT+'bed_base.npy',bed); np.save(OUT+'M_base.npy',M)
