# signed outline miss along the photo's outline, mm (+ = clay outside), where over .2
import sys,numpy as np
from scipy import ndimage as nd
from concurrent.futures import ProcessPoolExecutor
from places import BOX,C
from see import cast
from side import clay
from sheets import edge
D=sys.argv[1]
def one(v):
    F=clay(D); x0,y0,x1,y1=BOX[v]; q=(x0-60,y0-60,x1+60,y1+60); M=nd.binary_fill_holes(np.load(f'{D}/masks.npz')[v][q[1]:q[3],q[0]:q[2]]); T=nd.binary_fill_holes(np.isfinite(cast(F,C[v],q,1.)[0]))
    sd=(nd.distance_transform_edt(~T)-nd.distance_transform_edt(T))/C[v].px_mm; e=edge(M); s=-sd[tuple(np.round(e[:,::-1]).astype(int).T)]; e=e+q[:2]; out=[]; step=len(e)//70
    for i in range(0,len(e),step):
        a=s[i:i+step]; m=a[np.abs(a).argmax()]
        if abs(m)>.2: out.append((*e[i+np.abs(a).argmax()].astype(int).tolist(),round(float(m),2)))
    return v,np.percentile(np.abs(s),[50,95]).round(3),out
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex:
        for v,p,o in ex.map(one,'FRLB'): print(v,p,*o)
