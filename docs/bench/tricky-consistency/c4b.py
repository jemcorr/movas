import math
def x(t,z,w=0.5):
    wd=w*math.sqrt(1-z*z)
    return 88+1092*math.exp(-z*w*t)*(math.cos(wd*t)+(z/math.sqrt(1-z*z))*math.sin(wd*t))
def fe(z,w=0.5):
    for t in range(0,3000):
        if 64<=x(t,z,w)<=112: return t
def okE(z,w=0.5):
    e=fe(z,w); return all(64<=x(t,z,w)<=112 for t in range(e,3000))
def mn(z,w=0.5): return min(x(t,z,w) for t in range(0,3000))
lo,hi=0.70,0.95
for _ in range(80):
    m=(lo+hi)/2
    if okE(m): hi=m
    else: lo=m
print('zeta_min(entered)',repr(hi),'min x',mn(hi),'entered frame',860+fe(hi))
for z in (0.70,0.76,0.78,0.80,0.85,0.90,0.9119):
    e=fe(z); print(z,'entered',860+e,'okE',okE(z),'min',round(mn(z),3),'argmin',860+min(range(3000),key=lambda t:x(t,z)), 'x at frames', [round(x(t,z),2) for t in range(5,14)])
# strict criterion with free omega
best=[]
for wi in range(30,301,1):
    w=wi/100
    for zi in range(50,1000,2):
        z=zi/1000
        if all(64<=x(t,z,w)<=112 for t in range(7,3000)) and mn(z,w)<=87:
            best.append((w,z)); 
print('strict feasible (w,z) count',len(best), best[:3], best[-3:] if best else None)
