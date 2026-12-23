import sys; sys.path.insert(0,'.')
import numpy as np, form
from clay import Clay
got=[];T=Clay.tube
def spy(s,line,n1,n2,a,b,sharp=2.):
    if len(line) in (900,1800): got.append(line)
    return T(s,line,n1,n2,a,b,sharp)
Clay.tube=spy
form.build(.3)
for k,l in zip('+-',got):
    b=np.array(form.START[k]).mean(0); q=l[:,1:]; i=np.linalg.norm(l-b,axis=1).argmin()
    e=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]; e-=e[i]
    s=np.arange(0,12.1,1.); y=np.stack([np.interp(s,e,q[:,j]) for j in (0,1)],1)
    d=np.diff(y,axis=0); a=np.unwrap(np.arctan2(d[:,1],d[:,0])); print(k,'turn seen from the side, deg per mm, 0 to 12 mm out from the border:',np.abs(np.degrees(np.diff(a))).round(0))
