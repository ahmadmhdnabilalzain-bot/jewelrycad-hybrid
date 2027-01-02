"""everything the sign-off asks of a casting, before it: one call to analyse a part"""
import sys; sys.path[:0]=['engine']
import numpy as np, castability as C, trimesh, time, gc
from bench import nicks; from cad import quality
w=sys.argv[1]
with np.load(f'/tmp/met/arm/new_{w}.npz') as k: P={str(n):(k[f'{n}_v'],k[f'{n}_f']) for n in k['names']}
print(w,'g',round(sum(abs(trimesh.Trimesh(*p,process=False).volume) for p in P.values())*.01555,2),flush=True)
for n,(v,f) in P.items():
    m=trimesh.Trimesh(v,f,process=False); print(w,n,'nicks',nicks.find(m)[:3],'detail',quality.detail_check(m)['failing'],end=' ',flush=True); del m
    c,F=C.analyse(v[f],kind='bracelet',karat=18,scale=1.0)
    print(c['verdict'],{k:x['verdict'] for k,x in c['checks'].items()},c['checks']['flow']['reasons'],c['checks']['thickness']['reasons'],[r[:300] for r in c['risky'] if 'film' in r or 'drawn' in r],flush=True); del c,F; gc.collect()
