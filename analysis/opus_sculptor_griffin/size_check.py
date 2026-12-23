"""Force the head's box to the record's ratios inside the camera fit, more and more; see what the spare brow marks say.   size_check.py <work folder>

Prints: share forced | L, H, W over L | degrees each camera turns | miss of the brow marks (mm) | marks in the fit | camera distances (mm) | camera heights (degrees)."""
import sys,json,numpy as np
from concurrent.futures import ProcessPoolExecutor
from scipy.optimize import least_squares
from scipy.spatial import ConvexHull
from cams import *; from places import C
from side import clay
F=clay(sys.argv[1],'head'); h=np.argwhere(F.f<0)*F.step+F.lo; h=h[ConvexHull(h).vertices]; want=np.array([25.4,19.1,20.6]); now=np.ptp(h,axis=0)
# the six outermost places, as pixels in the photos in which they stand on the outline or in sight
E=[]; see=[('RLB','FRL'),('FRLB','FRLB'),('FB','FB')]
for a,(lo,hi) in enumerate(see):
    for i,vs in ((h[:,a].argmin(),lo),(h[:,a].argmax(),hi)): E.append({v:C[v].project(h[i])[0] for v in vs})
def box(c):      # along the piece's axes as `aligned` lays them
    p=np.array([meet(c,e)[0] for e in E]); return np.array([p[2*a+1]-p[2*a] for a in range(3)])
def axes(c):
    at=lambda n: meet(c,MARKS[n])[0]; z=np.mean([(at(a)-at(b))/np.linalg.norm(at(a)-at(b)) for a,b in PAIRS],0); z/=np.linalg.norm(z); x=c['R'].R[0]; x=x-z*(x@z); x/=np.linalg.norm(x); return np.stack([x,np.cross(z,x),z])
def size(c): return np.abs((axes(c)*box(c)).sum(1))
x0=fit(MARKS); base=unpack(x0)
def go(t):      # t=0: ratios as fitted; 1: the record's
    s0=size(base); goal=np.log((s0/s0[0])**(1-t)*(want/want[0])**t)
    def off(x):
        c=unpack(x); rows=[]
        for n,seen in MARKS.items():
            p,m=meet(c,seen); w=1/.25 if n.endswith('~') else 1/.07
            rows+=[((np.eye(3)-np.outer(d,d))@(p-o))*w for v,px in seen.items() for o,d in [c[v].rays(px)]]
        ps=np.array([meet(c,s)[0] for s in MARKS.values()]); free=[x[7*i+5]/.35 for i in range(4)]+[x[7*i+2]/.3 for i in range(4)]
        q=np.log(size(c)); return np.r_[np.concatenate(rows),free,ps.mean(0),x[7:10]/.05,x[13]/.001,(q-q[0]-goal)[1:]/.0004]
    x=least_squares(off,x0,loss='soft_l1',x_scale=np.tile([.1,.1,.1,3,3,.3,.1],4),max_nfev=60).x; c=unpack(x); A=axes(c); B=axes(base)
    k=want.mean()/size(c).mean(); turn={v:round(float(np.degrees(np.arccos(np.clip((np.trace((c[v].R@A.T)@(base[v].R@B.T).T)-1)/2,-1,1)))),1) for v in 'FRLB'}
    m={n:2*max(meet(c,s)[1].values())*k for n,s in MARKS.items()}; f=[v for n,v in m.items() if not n.endswith('~')]; w=sorted(m.items(),key=lambda a:-a[1])[:3]
    return t,(size(c)/size(c)[0]).round(3).tolist(),turn,{n:float(round(2*max(meet(c,s)[1].values())*k,2)) for n,s in CHECK.items()},'marks median %.3f worst'%np.median(f),[(n,float(round(v,2))) for n,v in w],{v:round(-c[v].t[2]*k) for v in 'FRLB'},{v:round(float(np.degrees(np.arcsin((c[v].R@A.T)[2,1]))),1) for v in 'FRLB'}
if __name__=='__main__':
    print('record H/L, W/L',(want/want[0]).round(3)[1:],'clay box',(now/now[0]).round(3)[1:])
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(go,[0,.25,.5,1.]): print(*r,sep=' | ')
