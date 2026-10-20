import numpy as np, trimesh, sys
dt=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')])
P='C:/Users/Opera/jewelrycad-training-data/extracted/3alola-earning1/'
def ld(p):
    n=int(np.fromfile(p,'<u4',count=1,offset=80)[0]); return np.memmap(p,dtype=dt,mode='r',offset=84,shape=(n,))
for f in ('3alola-earning1-without.stl','3alola-earning1.stl'):
    v=np.asarray(ld(P+f)['v'],dtype=np.float64)*10  # cm->mm
    vol=np.einsum('ij,ij->i',v[:,0],np.cross(v[:,1],v[:,2])).sum()/6
    area=np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=1).sum()/2
    print(f,'vol mm3 %.2f area mm2 %.1f'%(vol,area), 'ext', (v.reshape(-1,3).max(0)-v.reshape(-1,3).min(0)).round(2))
for nm in ('added','removed'):
    m=trimesh.load(f'alola_{nm}.stl'); m.apply_scale(10)
    c=m.split(only_watertight=False)
    print(nm,'faces',len(m.faces),'area %.1f'%m.area,'pieces',len(c))
    big=sorted(c,key=lambda x:-x.area)[:8]
    for b in big: print('   area %.2f faces %d ext %s ctr %s'%(b.area,len(b.faces),b.extents.round(2),b.bounds.mean(0).round(2)))
