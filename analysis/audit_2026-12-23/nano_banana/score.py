from PIL import Image
import numpy as np
from scipy.ndimage import binary_erosion
for n in('rg193','rg230'):
    t=np.load(f'truth_{n}.npz'); D=t['depth']; Nt=t['normal']; N=D.shape[0]
    g=np.asarray(Image.open(f'normal_{n}.img').convert('RGB').resize((N,N),Image.LANCZOS),float); v=g/255*2-1; v[...,0]*=-1; L=np.linalg.norm(v,axis=-1); fg=g.max(-1)>60; v/=L[...,None]+1e-9
    d=np.asarray(Image.open(f'depth_{n}.img').convert('L').resize((N,N),Image.LANCZOS),float); fd=d>25
    ok=~np.isnan(D); a=np.asarray(Image.open(f'in_{n}.png').resize((N,N)),float); stone=(a[...,0]-a[...,2]<14)&(a.mean(-1)<235)
    y,x=np.mgrid[:N,:N]
    regs={'whole':np.ones((N,N),bool),'head':y<(.335*N if n=='rg193' else .39*N)}
    regs['band']=~regs['head']
    print('==',n,'outline overlap google/photo-STL',round((fg&ok).sum()/(fg|ok).sum(),3))
    for r,m in regs.items():
        q=binary_erosion(ok&fg,iterations=2)&m&~stone
        ang=np.degrees(np.arccos(np.clip((v[q]*Nt[q]).sum(-1),-1,1)));
        flat=np.degrees(np.arccos(np.clip(Nt[q][:,2],-1,1)))
        q2=binary_erosion(ok&fd,iterations=2)&m&~stone; A=np.stack([d[q2],np.ones(q2.sum())],1); w=np.ones(q2.sum())
        for _ in range(20): c=np.linalg.lstsq(A*w[:,None],D[q2]*w,rcond=None)[0]; e=D[q2]-A@c; w=1/np.sqrt(np.maximum(abs(e),.02))
        i,j=np.random.default_rng(0).integers(0,q2.sum(),(2,200000)); dz=D[q2][i]-D[q2][j]; far=abs(dz)>.5; pair=((d[q2][i]-d[q2][j])*dz>0)[far].mean()
        print(f'{r:6} normals median {np.median(ang):.1f} deg, 90% under {np.percentile(ang,90):.0f} (flat guess {np.median(flat):.0f}) | depth: median err {np.median(abs(e)):.2f} mm, 90% under {np.percentile(abs(e),90):.2f}, slope {c[0]:.4f}, range {np.ptp(np.percentile(D[q2],[1,99])):.1f} mm, order right {pair:.1%}')
