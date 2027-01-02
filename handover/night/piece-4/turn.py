import sys;sys.path[:0]=['engine'];import numpy as np,trimesh,detail_metrics as D
def read(f):
    m=trimesh.load(f);g=D.graded_pairs(m)['turn'];return g
A=[];
for f in sys.argv[1:]:
    p,v=read(f);A.append((p,v));print(f.split('/')[-1][:40],'pairs',len(v),'p95',round(np.percentile(v,95),2),'over5 %',round(100*(v>5).mean(),2),flush=True)
B=np.array([2.,2.,2.]);H=[]
for p,v in A:
    k=np.floor(p/B).astype(int);d={}
    u,i,n=np.unique(k,axis=0,return_inverse=True,return_counts=True);b=np.bincount(i.reshape(-1),weights=v>5)
    H.append({tuple((c*2+1).tolist()):(int(n_),int(b_)) for c,n_,b_ in zip(u,n,b)})
if len(A)==2:
    keys=set(H[0])|set(H[1]);d=sorted(keys,key=lambda c:-(H[1].get(c,(0,0))[1]-H[0].get(c,(0,0))[1]))
    for c in d[:25]:print(c,'old',H[0].get(c),'new',H[1].get(c))
else:
    for c in sorted(H[0],key=lambda c:-H[0][c][1])[:25]:print(c,H[0][c])
