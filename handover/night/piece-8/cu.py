import sys; sys.path[:0]=['engine','agent/pieces/scrollband']
import build as B,carving as C,numpy as np; from bench import cuts
m,_=B.castings('light' in sys.argv); r=cuts.find(m); r=r if isinstance(r,list) else r[0]
for c in r[:14]:
    a=c['at']; s=np.arctan2(a[0],a[2])*B.R-B.PHOTO_S0; sc=((s-B.CARVED_S+B.PITCH/2)%B.PITCH-B.PITCH/2)/B.K; print({k:v for k,v in c.items() if k!='path'},'fleur-s %.2f v %.2f'%(sc,a[1]/B.K))
