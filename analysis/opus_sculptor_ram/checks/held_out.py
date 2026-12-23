import sys; sys.path.insert(0,'.')
import numpy as np, cams, look, form
from marks import MARKS,_AT
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Ro
folder=sys.argv[1]
_,_,_,x=cams.fit(MARKS); base=cams.fit(MARKS)[0]
# cobra foot - left out, but started from the full answer instead of from scratch
names=[n for n in MARKS if len(MARKS[n])>1]; i=names.index('cobra foot -')
x1=np.delete(x,np.arange(26+3*i,29+3*i))
c=cams.fit({k:m for k,m in MARKS.items() if k!='cobra foot -'},x1)[0]
dg=lambda A,B:np.degrees(np.linalg.norm(Ro.from_matrix(A.R@B.R.T).as_rotvec()))
print('cobra foot - out, good start: turn deg',{v:round(dg(c[v],base[v]),1) for v in 'LRQ'},'its miss mm',round(cams.meet(c,MARKS['cobra foot -'])[1],2))
mesh=form.build(.15).mesh(); C=cams.load()
parts={'ring':lambda p:(p[:,2]<-9)&(p[:,1]<12.3),'cobra+disc':lambda p:p[:,1]>7,'muzzle':lambda p:(p[:,2]>6)&(p[:,0]>-5)&(p[:,0]<6)}
for name,part in parts.items():
    for v in 'LR':
        cam=C[v]
        for turn in range(5):
            _,a,b,m,_=look.miss(mesh,cam,v,folder)
            on,_,p=look.see(mesh,cam,v,m.shape[1]); pl=np.zeros((*on.shape,3)); pl[on]=p
            b=b[on[b[:,0],b[:,1]]]; rim=pl[b[:,0],b[:,1]]
            s=a[::6]; far,i=cKDTree(b).query(s); ok=far<1.5*look.MM[v]; q=rim[i[ok]]; t=s[ok][:,::-1]+[int(_AT[v][0]),int(_AT[v][1])]
            h=part(q)
            if turn==4: break
            R0,t0=cam.R,cam.t
            mk=lambda e:cams.Camera((Ro.from_rotvec(e[:3]/20)*Ro.from_matrix(R0)).as_rotvec(),t0+e[3:]*[1,1,20],cam.f,cam.c*2)
            o=least_squares(lambda e:np.r_[np.linalg.norm(mk(e).project(q[~h])[0]-t[~h],axis=1)/look.MM[v],e*.05],np.zeros(6),loss='soft_l1',f_scale=.12); cam=mk(o.x)
        d=(t[h]-cam.project(q[h])[0])/look.MM[v]; f=(1 if v=='R' else -1)
        n=np.linalg.norm(d,axis=1)
        print(f'{name:11} held out, {v}: turned {dg(cam,C[v]):.1f} deg; held-out miss median {np.median(n):.2f}, 90 % {np.percentile(n,90):.2f}; shift forward {np.median(d[:,0])*f:+.2f}, down {np.median(d[:,1]):+.2f} mm')
