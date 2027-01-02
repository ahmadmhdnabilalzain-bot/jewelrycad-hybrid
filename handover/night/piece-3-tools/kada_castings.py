import sys; sys.path[:0]=['engine','agent/pieces/met446732']
import numpy as np, castability as C, trimesh, gc, build as b
from bench import nicks; from cad import quality
from seats import manifold_to_trimesh as T
for w,walls in(('s',b.STANDARD),('l',b.LIGHT)):
    S,L=b.bodies(walls); P={'short':T(S),'long':T(L)}
    if w=='s': P|={'pin':T(b.cast_pin()),'ball':T(b.clasp_ball(False))}
    print(w,'g halves',round((S.volume()+L.volume())*.01555,2),'size',np.ptp(np.vstack([P['short'].vertices,P['long'].vertices]),0).round(2),flush=True); del S,L
    for n,m in P.items():
        m.export(f'/tmp/met/w/k_{w}_{n}.ply')
        print(w,n,'wt',m.is_watertight,len(m.split(only_watertight=False)),'nicks',nicks.find(m)[:3],'detail',quality.detail_check(m)['failing'],end=' ',flush=True)
        c,F=C.analyse(m.vertices[m.faces],kind='bracelet',karat=18,scale=1.0)
        print(c['verdict'],{k:x['verdict'] for k,x in c['checks'].items()},c['checks']['flow']['reasons'],c['checks']['thickness']['reasons'],[r[:300] for r in c['risky']][:6],flush=True); del c,F; gc.collect()
print('done')
