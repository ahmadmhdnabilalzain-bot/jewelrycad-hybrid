# the front outline beside the viewer's-left brow, read off the rendered field along x: px per row, ours and photo
import os,sys,numpy as np,form
S=os.environ['S']; c=form.block(.1)
ph=([690,706,718,730,737,743,754,771,793],[432,429,426.5,424.5,423,423,436.5,436.5,443])
for n in sys.argv[1:]:
    c.f=np.load(f'{S}/cache/{n}.npy'); i0=int((-8.3-c.lo[0])/.1); best={}
    for j in range(int((-3-c.lo[1])/.1),int((2.5-c.lo[1])/.1)):
        for l in range(int((.5-c.lo[2])/.1),int((6-c.lo[2])/.1)):
            f=c.f[i0:i0+40,j,l]; s=np.flatnonzero(f<0)
            if len(s) and s[0]>0:
                k=s[0]; x=k-1+f[k-1]/(f[k-1]-f[k]); u=form.CAM['F'].project(c.lo+.1*np.array([[i0+x,j,l]]))[0][0]-(320,150); y=int(round(u[1]/2)*2); best[y]=min(best.get(y,999),u[0])
    print(n,[(y,round(best.get(y//2*2,np.nan),1),p) for y,p in zip(*ph)])
