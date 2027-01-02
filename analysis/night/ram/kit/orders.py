# the same sprue plan, its rods united in other orders: a plan that only passes in one of them is luck
import os,sys,gc,random,numpy as np,trimesh,metal as M,castability
S=os.environ['S']; md,n=sys.argv[1:3]; z=np.load(f'{S}/{md}/{n}.npz'); F=M.FEEDERS
for seed in map(int,sys.argv[3:]):
    M.FEEDERS=random.Random(seed).sample(F,len(F)) if seed else F
    w,_=M.fed(trimesh.Trimesh(z['v'],z['f'],process=False),n); r,_=castability.analyse(w.triangles,kind='pendant',karat=18,scale=1.0); f=r['checks']['flow']; del w; gc.collect()
    print(md,n,seed,f['verdict'],[(m['centre'],m['mass_volume_mm3']) for m in f['isolated_masses'] if m['mass_volume_mm3']>.15],flush=True)
