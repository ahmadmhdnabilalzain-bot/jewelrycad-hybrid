import sys,numpy as np
from core import Field
z=np.arange(-3,3.01,.25)
for n in sys.argv[1:]:
    d=np.load(n); F=Field(d['f'],float(d['step']),d['lo']); print(n.split('/')[-1])
    for y in (-1.2,-1.8,-2.4,-3.,-3.6):
        x=np.arange(11,2,-.02); v=F(np.stack(np.broadcast_arrays(x[None],np.float64(y),z[:,None]),-1)); k=(v<0).argmax(1); print(y,x[k].round(1))
