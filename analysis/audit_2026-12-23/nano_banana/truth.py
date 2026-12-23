import sys; sys.path.insert(0,'/home/user/jewelrycad-hybrid/engine')
import numpy as np, trimesh
from PIL import Image
from scipy.optimize import minimize
from bench import camera
from scipy.ndimage import binary_closing, zoom
STL={'rg193':'z/1 (193).stl','rg230':'z/1 (230).stl'}; PH={'rg193':'z/1-193-@R-viwe2.png','rg230':'z/1-230-@R-viwe2.png'}
R0=camera._rotation(.9518,-.6857,.9619)
from scipy.spatial.transform import Rotation as Ro
def proj(P,x):
    R=Ro.from_rotvec(x[:3]).as_matrix()@BASE; Q=P@R.T; d=x[3]*80; z=d-Q[:,2]
    return np.stack([x[4]*1000+x[6]*90*d*Q[:,0]/z, x[5]*1000-x[6]*90*d*Q[:,1]/z],1),Q[:,2],R
def splat(P,x,n):
    uv,_,_=proj(P,x); k=(uv*n/2600).astype(int); ok=((k>=0)&(k<n)).all(1); m=np.zeros((n,n),bool); m[k[ok,1],k[ok,0]]=1; return m
def photo(n):
    a=Image.open(PH[name]).convert('RGBA'); w=np.asarray(a.resize((n,n),Image.LANCZOS),float)
    return w[...,3]>235
if __name__=='__main__':
    name=sys.argv[1]; m=trimesh.load(STL[name]); P,_=trimesh.sample.sample_surface(m,60000,seed=1); P=np.asarray(P)
    n=260; T=photo(n); best=None
    c=camera.Camera(R0,83.93,91.139*83.93,1151.5,1338.4,2600,2600)
    uv0,_=c.project(np.array([[0,0,0.],[0,0,10],[5,0,0]])); 
    for flip,TW in ([(np.eye(3),0)] if name=='rg193' else [(np.eye(3),0.),(np.eye(3),.12),(np.diag([-1,-1,1.]),0.)]):
        BASE=R0@flip; 
        if not best: print('proj check',uv0.round(),proj(np.array([[0,0,0.],[0,0,10],[5,0,0]]),[0,0,0,83.93/80,1.1515,1.3384,91.139/90])[0].round())
        from scipy.ndimage import distance_transform_edt as edt
        DT=np.minimum(edt(~T),25); iou=lambda x:(lambda s:(s&T).sum()/(s|T).sum())(binary_closing(splat(P,x,n)))
        def loss(x):
            s=binary_closing(splat(P,x,n))
            if s.sum()<500: return 99
            return DT[s].mean()+np.minimum(edt(~s),25)[T].mean()
        x0=np.array({'rg193':[-.01,.016,-.006,2.1,1.29,1.414,1.005],'rg230':[TW,0,0,2.1,1.33,1.414,1.005]}[name]); sx=np.vstack([x0]+[x0+np.eye(7)[i]*v for i,v in enumerate([.08,.08,.08,.2,.03,.03,.04])])
        r=minimize(loss,x0,method='Nelder-Mead',options=dict(initial_simplex=sx,maxiter=260,xatol=1e-4,fatol=1e-4))
        r=minimize(loss,r.x,method='Nelder-Mead',options=dict(initial_simplex=np.vstack([r.x]+[r.x+np.eye(7)[i]*v for i,v in enumerate([.03,.03,.03,.1,.01,.01,.015])]),maxiter=260))
        print(name,'start',round(iou(x0),3),'overlap',round(iou(r.x),3),r.x.round(3).tolist())
        if best is None or r.fun<best[0]: best=(r.fun,r.x,BASE)
    BASE=best[2]; x=best[1]; N=1024; P,f=trimesh.sample.sample_surface(m,6000000,seed=2); P=np.asarray(P); uv,z,R=proj(P,x)
    nn=m.face_normals[f]@R.T; eye=np.array([0,0,x[3]*80]); view=eye-P@R.T; front=(nn*view).sum(1)>0
    k=(uv*N/2600).astype(int); ok=((k>=0)&(k<N)).all(1)&front; i=k[ok,1]*N+k[ok,0]; zz=z[ok]; o=np.argsort(zz); dep=np.full(N*N,np.nan); nor=np.zeros((N*N,3)); dep[i[o]]=zz[o]; nor[i[o]]=nn[ok][o]
    np.savez(f'truth_{name}.npz',depth=dep.reshape(N,N),normal=nor.reshape(N,N,3),x=x,BASE=BASE)
    v=(nor.reshape(N,N,3)*[-1,1,1]+1)/2*255; v[np.isnan(dep.reshape(N,N))]=0; Image.fromarray(v.astype('uint8')).save(f'truth_{name}.png')
