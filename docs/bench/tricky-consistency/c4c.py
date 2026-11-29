import math
def x(t,z,w=0.5):
    wd=w*math.sqrt(1-z*z)
    return 88+1092*math.exp(-z*w*t)*(math.cos(wd*t)+(z/math.sqrt(1-z*z))*math.sin(wd*t))
def fe(z,w=0.5):
    for t in range(3000):
        if 64<=x(t,z,w)<=112: return t
def mn(z,w=0.5): return min(x(t,z,w) for t in range(3000))
zmin=0.7720396260966187; zmax=0.9119412716792383
for z in (zmin,zmax):
    e=fe(z); print(z,'entry',860+e,'x(7)',x(7,z),'min',mn(z),'argmin',860+min(range(3000),key=lambda t:x(t,z)),'max after entry', max(x(t,z) for t in range(e,3000)))
z,w=0.772,0.51
print('w.51 z.772 strict', all(64<=x(t,z,w)<=112 for t in range(7,3000)), x(7,z,w), mn(z,w))
# least x(7) achievable with omega .5 while min>=64: at zeta_min
