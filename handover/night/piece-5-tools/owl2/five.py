# the five refused lines again, with the sign-off's own functions, on a saved owl
import sys,pickle,numpy as np
R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import final_check as fc, castability as c, manifold3d as m3
from bench import gem_fit, cuts, checklist, lean
p=pickle.load(open(sys.argv[1],'rb')); m=p.metal
print('seat',gem_fit.check(m,p.stones,p.as_set),flush=True)
ex=checklist.expected(p.order,None) if hasattr(checklist,'expected') else None
import dataclasses
ex=dataclasses.replace(ex,stones=p.photo_stones) if hasattr(p,'photo_stones') and hasattr(ex,'stones') else ex
r=fc.check_hollow_walls(m,fc._surface(m),ex,p.stones); print('hollow',r.status,r.value if hasattr(r,'value') else '',r.reason,flush=True)
f=cuts.find(m); print('cuts',sorted((round(k['mm'],3),k['at']) for k in f[0])[:4],flush=True)
M=m3.Manifold(m3.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32))); B=sorted(M.decompose(),key=lambda b:-b.volume())
F=c.thickness_field(B,max_points=400000,seed=0); facing=np.zeros(len(F['T'])); across=c.through(B,F,c.SERVICE_WALL_MM,facing=facing)
t=c.judge_true_walls(F,across,facing,p.stones); print('walls',t and (round(t['area'],2),t['refused'],t['line']),flush=True)
