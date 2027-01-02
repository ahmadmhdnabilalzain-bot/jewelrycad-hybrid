import sys,pickle,re,collections,numpy as np; W=__import__('os').environ['SUN_W']+'/w/'; sys.path[:0]=['engine']
F=pickle.load(open(W+'F_'+sys.argv[1]+'.pkl','rb'))[1]; s,w,names=pickle.load(open(W+'wax_'+sys.argv[1]+'.pkl','rb')); A=F['A']
from scipy.spatial import cKDTree
kn=w>=0; t=cKDTree(F['P'][s[kn]]); d,i=t.query(F['P'][s]); ow=w[kn][i]
def g(n):
    n=n.split()[0]
    for k,v in (('shank','grid inside the shank'),('side_wall:316','gallery ovals'),('side_wall:317','outer rail'),('side_wall:334','rope on the rail'),('side_wall:335','rope on the rail'),('outer_petal:454','petal grains'),('outer_petal','petal ropes'),('scrolls','scrolls'),('rosette','rosettes'),('leaf','leaves'),('ties','ties')):
        if n.startswith(k): return v
    return n
G=np.array([g(names[j]) for j in ow]); tot=A[s].sum()
for k in sorted(set(G),key=lambda k:-A[s][G==k].sum()): u=s[G==k]; print(f'{k:24s} {A[u].sum():6.1f} mm2 {100*A[u].sum()/tot:4.0f} %  {np.percentile(F["T"][u],5):.2f} to {np.percentile(F["T"][u],95):.2f}')
