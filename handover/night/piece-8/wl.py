import sys; sys.path[:0]=['/tmp/piece8','engine','agent/pieces/scrollband']
import build as B, castability_nc as N, numpy as np
for l in (False,True):
    for s in (False,True):
        m=B.castings(l,s)[0]; _,b,_=N._read_solid(np.asarray(m.triangles,float),1.0,None,False,False); F,a,f=N.read_walls(b,N.TRUE_WALL_MM); w=N.true_walls(F,a,f); print('light' if l else 'std','set' if s else 'cast','thin walls',[(round(x[0],3),round(x[1],3),F['P'][x[2]].mean(0).round(2).tolist()) for x in w[:4]],flush=True)
