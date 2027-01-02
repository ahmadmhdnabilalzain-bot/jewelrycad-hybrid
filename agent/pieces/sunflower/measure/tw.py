# the lead's wall rule (claude/night-casting, castability.judge_true_walls) on r_<name>.pkl or an STL
import sys,pickle,time,numpy as np; C='engine'; sys.path[:0]=[C]
W=__import__('os').environ['SUN_W']+'/w/'
import castability as K, trimesh
n=sys.argv[1]; m,gs=(trimesh.load(n),()) if n.endswith('.stl') else pickle.load(open(W+f'r_{n}.pkl','rb')); t=time.time()
prep,bodies,_=K._read_solid(np.asarray(m.triangles,float),1.0,None,False,False); got=K.read_walls(bodies,K.TRUE_WALL_MM)
r=K.judge_true_walls(*got,gs); print(round(time.time()-t),'s',r and (r['refused'],r['line']))
F,a,f=got
for area,mm,sel in K.true_walls(F,np.where(a<.245,a,np.inf),f)[:int(sys.argv[2]) if len(sys.argv)>2 else 40]:
    p=F['P'][sel]; print(round(area,2),round(mm,3),np.median(p,0).round(2).tolist(),'size',np.ptp(p,0).round(2).tolist())
