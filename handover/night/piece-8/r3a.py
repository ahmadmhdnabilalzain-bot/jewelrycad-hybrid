import sys; S='/tmp/piece8'; sys.path[:0]=[S,'engine','agent/pieces/rehearsal_r3']
import build as B, castability_nc as N, export, numpy as np; from bench import razor_fins
for l in (False,True):
    p=B.build(S+'/photos/r3.jpg',l); m=p.metal; e=export.pinch_edges(m)
    print('light' if l else 'std',round(m.volume*.0155,3),'g tight',m.is_watertight,'bodies',m.body_count,'size',np.ptp(m.vertices,0).round(2),'bare',round(float(np.linalg.norm(np.diff(e,axis=1),axis=2).sum()),3) if len(e) else 0,'fins',razor_fins.fins(m)[:3],flush=True)
    _,b,_=N._read_solid(np.asarray(m.triangles,float),1.0,None,False,False); F,a,f=N.read_walls(b,N.TRUE_WALL_MM); w=N.true_walls(F,a,f); print('thin walls',[(round(x[0],3),round(x[1],3),F['P'][x[2]].mean(0).round(2).tolist()) for x in w[:5]],flush=True)
print(p.remarks[2])
