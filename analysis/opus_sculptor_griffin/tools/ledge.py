# the shield's step on the beak: how much the skin drops across its ledge, read square to the ledge on the side photo
import sys,numpy as np
from core import Field; from places import C; from relief import hit; from masses import LEDGE; from planes import along
for n in sys.argv[1:]:
    z=np.load(n); F=Field(z['f'],float(z['step']),z['lo']); print(n.split('/')[-1])
    for v in 'RL':
        l=along(np.array(LEDGE[v],float),9); out=[]
        for x,y in l:
            t=np.arange(-30,31,1.); p,_=hit(F,C[v],np.stack([np.full(len(t),x),y+t],1)); N=F.normal(p[:12],.3).mean(0) if np.isfinite(p[:12]).all() else np.full(3,np.nan); h=(p-p[0])@N; a=np.polyfit(t[:20],h[:20],1); out.append(float((np.polyval(a,t)-h)[40:].max()))
        print('  ',v,'drop from tip to socket, mm',np.round(out,2))
