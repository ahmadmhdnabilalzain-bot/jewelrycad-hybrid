import sys,pickle,time,numpy as np,manifold3d as m3,trimesh; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import castability as c
def read(m,stones,tag):
    t=time.time(); M=m3.Manifold(m3.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32))); B=sorted(M.decompose(),key=lambda b:-b.volume())
    for thr in (.25,.30):
        got=c.read_walls(B,thr)
        if got is None: print(tag,thr,'nothing read',flush=True); continue
        if thr==.25: r=c.judge_true_walls(*got,stones); print(tag,'RULE',r and (round(r['area'],3),'refused' if r['refused'] else 'told',r['line']),flush=True)
        else: print(tag,'under .30:',[(round(a,2),round(mm,3),c.patch_place(got[0],sel,mm).round(2).tolist()) for a,mm,sel in c.true_walls(*got,thr=thr)][:8],round(time.time()-t),'s',flush=True)
if __name__=='__main__':
    for f in sys.argv[1:]:
        p=pickle.load(open(f,'rb')); m=p.metal; n=f.split('/')[-1]; read(m,p.stones,n)
        k=np.random.default_rng(1).permutation(len(m.faces)); read(trimesh.Trimesh(m.vertices,m.faces[k],process=False),p.stones,n+' shuffled')
