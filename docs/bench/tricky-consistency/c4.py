import math
w=0.50
def x(t,z):
    wd=w*math.sqrt(1-z*z)
    return 88+1092*math.exp(-z*w*t)*(math.cos(wd*t)+(z/math.sqrt(1-z*z))*math.sin(wd*t))
T=range(7,2000)  # frames 867.. (t = f-860)
def ok(z): return all(64<=x(t,z)<=112 for t in T)
def mn(z): return min(x(t,z) for t in T)
def feas(z): return ok(z)
# scan
prev=None
for i in range(7000,9999):
    z=i/10000
    f=feas(z); o=mn(z)<=87
    if f!=prev: print('z',z,'feasible',f,'min x',mn(z),'x(7)',x(7,z)); prev=f
# bisection for zeta_min (left edge>=64 & right<=1016 from 867)
lo,hi=0.70,0.95
for _ in range(80):
    m=(lo+hi)/2
    if ok(m): hi=m
    else: lo=m
zmin=hi; print('zeta_min',repr(zmin))
# zeta_max: min over frames x <= 87 (>=1 px overshoot past 88)
lo,hi=0.70,0.999
for _ in range(80):
    m=(lo+hi)/2
    if mn(m)<=87: lo=m
    else: hi=m
zmax=lo; print('zeta_max',repr(zmax))
for z in (zmin, zmax, 0.75,0.8):
    xs=[(860+t,round(x(t,z),3)) for t in range(0,30)]
    print(z,'min',mn(z),'argmin',min(T,key=lambda t:x(t,z))+860,'x(7)',x(7,z),'max after 7',max(x(t,z) for t in T))
