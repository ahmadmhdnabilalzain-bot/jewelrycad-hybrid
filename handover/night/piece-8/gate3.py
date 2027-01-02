import sys; S='/tmp/piece8'; sys.path[:0]=[S,'engine','agent/pieces/rehearsal_r3']
import build as B, castability_nc as N, export, numpy as np; from cad import quality; from bench import razor_fins, shown_loss, machines; P=[]
for l in (False,True):
    p=B.build(S+'/photos/r3.jpg',l); P.append(p)
    for n,m in (('cast',p.metal),):
        e=export.pinch_edges(m); print('light' if l else 'std',n,round(m.volume*.0155,3),m.is_watertight,len(m.faces),'pinch',round(float(np.linalg.norm(np.diff(e,axis=1),axis=2).sum()),3) if len(e) else 0,'fins',razor_fins.fins(m)[:3],flush=True)
    d=quality.detail_check(p.metal,stones=p.stones); print('detail',d['pass'],d['failing'])
    _,b,_=N._read_solid(np.asarray(p.metal.triangles,float),1.0,None,False,False); F,a,f=N.read_walls(b,N.TRUE_WALL_MM); w=N.true_walls(F,a,f); print('thin walls',[(round(x[0],3),round(x[1],3),F['P'][x[2]].mean(0).round(2).tolist()) for x in w[:5]])
    t=machines.table(p.metal,p.order); print({k:v for k,v in t['measures'].items() if k!='unmeasured_cuts'}); print([(k,v['answer'],v['why']) for k,v in t['printers'].items()],flush=True)
print('seen',shown_loss.words(shown_loss.find(*P)))
