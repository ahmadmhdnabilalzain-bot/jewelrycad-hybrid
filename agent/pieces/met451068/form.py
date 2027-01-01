"""Met 451068, the FORM only, before any ornament: proportions, counts and angles read from the photo. Not a casting file.

    PYTHONPATH=engine .venv/bin/python agent/pieces/met451068/form.py form.stl

Axis = Z while building, turned to +Y up at the end. mm; angles from the viewer, + to the right."""
import sys

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import PchipInterpolator as Pc
from scipy.interpolate import splev, splprep

M=m3d.Manifold; N=128
def rev(pts): return M.revolve(m3d.CrossSection([np.asarray(pts,float)]),N)
def at(a): a=np.radians(a); return np.array([np.sin(a),-np.cos(a),0.])      # towards angle a; the viewer is at -Y
def ball(c,r,n=48): return M.sphere(r,n).translate(list(map(float,c)))
def along(c,d,h,r0,r1=None,n=48):
    """a cylinder of height h centred on c with its axis along d"""
    d=np.asarray(d,float)/np.linalg.norm(d); u=np.cross(d,[0,0,1.] if abs(d[2])<.9 else [1.,0,0]); u/=np.linalg.norm(u); v=np.cross(d,u)
    T=np.c_[u,v,d,np.asarray(c,float)]; return M.cylinder(h,r0,r0 if r1 is None else r1,n,True).transform(T)
def tube(P,r,n=24):
    return M.batch_boolean([M.hull(ball(a,r,n)+ball(b,r,n)) for a,b in zip(P[:-1],P[1:])],m3d.OpType.Add)
BAR,THICK=1.6,.75
UP=dict(low=[0,33,72,126,180,-129,-78,-38],top=[1,46,88,134,180,-136,-90,-45])
LO=dict(top=[4,43,88,133,180,-137,-90,-42],low=[3,46,90,135,180,-135,-90,-44])
def bar(a0,r0,z0,a1,r1,z1):
    p,q=at(a0)*r0+[0,0,z0],at(a1)*r1+[0,0,z1]; d=q-p; L=np.linalg.norm(d); d/=L; n=(at(a0)+at(a1)); n-=d*(n@d); n/=np.linalg.norm(n); s=np.cross(n,d)
    return M.cube([BAR,THICK,L],True).transform(np.c_[s,n,d,(p+q)/2]),n
def disc(a,r,z,n,dia,t=.45): return along(at(a)*r+[0,0,z]+n*.0,n,t,dia/2)
def build():
    o={}
    hook=np.array([(1848,790),(1848,765),(1857,746),(1880,730),(1930,715),(1970,698),(2010,665),(2035,615),(2044,545),(2030,475),(1990,408),(1930,358),(1852,331),(1770,350),(1705,400),(1665,465),(1651,530),(1655,600),(1685,655),(1750,702)],float)
    K=31.; X=lambda x:(x-1854)/K; Z=lambda y:(2390-y)/29.67
    t,_=splprep(hook.T,s=30); h=np.array(splev(np.linspace(0,1,90),t)).T
    o['hook']=tube(np.c_[X(h[:,0]),0*h[:,0],Z(h[:,1])],.5)
    o['tube']=rev([(0,48.8),(.88,48.8),(.88,54.6),(0,54.6)])+rev([(0,47.9),(1.0,47.9),(1.0,48.9),(0,48.9)])
    c=45.6; o['ball']=M.sphere(2.72,N).translate([0,0,c])+rev([(2.3,c-.45),(2.85,c-.45),(2.85,c+.45),(2.3,c+.45)])+rev([(0,42.0),(1.3,42.0),(1.3,43.6),(0,43.6)])
    o['ball']-=M.sphere(2.1,64).translate([0,0,c])
    o['collar']=rev([(0,40.9),(2.45,40.9),(2.3,41.9),(1.85,43.0),(1.55,43.0),(1.45,42.3),(0,42.3)])
    b=[]; d=[]
    for a0,a1,w in zip(UP['low'],UP['top'],[2.33,2.05,2.25,2.2,2.25,2.3,2.2,2.25]):
        m,n=bar(a0,5.05,33.5,a1,2.2,41.4); b.append(m); d.append(disc(a0,5.0,34.6,n,w).translate(list(n*.5))); d.append(disc(a1,2.3,41.0,n,1.55).translate(list(n*.32)))
    o['upper cage']=M.batch_boolean(b,m3d.OpType.Add); 
    b=[]
    for a0,a1 in zip(LO['top'],LO['low']):
        m,n=bar(a0,4.5,24.6,a1,2.15,17.3); b.append(m); d.append(disc(a0,4.25,23.6,n,2.25).translate(list(n*.5))); d.append(disc(a1,2.15,17.6,n,1.5).translate(list(n*.32)))
    o['lower cage']=M.batch_boolean(b,m3d.OpType.Add); o['discs']=M.batch_boolean(d,m3d.OpType.Add)
    # fluted shell, open at both ends
    prof=np.array([(33.1,5.55),(32.5,6.0),(31.5,6.85),(30.6,7.6),(29.8,7.98),(29.0,8.05),(28.3,7.85),(27.6,7.3),(26.6,6.55),(25.5,5.65),(24.9,5.2)])
    zz=np.linspace(24.9,33.1,70); rr=Pc(prof[::-1,0],prof[::-1,1])(zz); th=np.linspace(0,2*np.pi,32*16,endpoint=False)
    amp=.28*np.sin(np.pi*np.clip((zz-24.9)/8.2,0,1))**.4
    wave=np.abs(np.cos(16*th))**.8-1                                 # round ridges, narrow valleys
    def skin(off): return np.array([np.c_[(r+off+2*a*wave*.5)*np.cos(th),(r+off+2*a*wave*.5)*np.sin(th),0*th+z] for z,r,a in zip(zz,rr,amp)])
    def solid(P):
        n,m,_=P.shape; V=np.r_[P.reshape(-1,3),[[0,0,P[0,0,2]],[0,0,P[-1,0,2]]]]; i=np.arange(m); j=(i+1)%m; F=[]
        for k in range(n-1): F+=[np.c_[k*m+i,k*m+j,(k+1)*m+j],np.c_[k*m+i,(k+1)*m+j,(k+1)*m+i]]
        F+=[np.c_[j,i,0*i+n*m],np.c_[(n-1)*m+i,(n-1)*m+j,0*i+n*m+1]]; return M(m3d.Mesh(V.astype('f4'),np.concatenate(F).astype('u4')))
    o['fluted']=solid(skin(0))-solid(skin(-.68))-rev([(0,24),(4.1,24),(4.1,26),(0,26)])-rev([(0,32),(4.9,32),(4.9,34),(0,34)])
    o['bands']=rev([(4.9,32.6),(5.85,32.6),(5.7,33.75),(4.9,33.75)])+rev([(4.05,24.4),(4.85,24.4),(5.3,25.6),(4.05,25.6)])
    # cluster: 5, 4, 3 beads, each of the upper two tiers with a raised boss that looks outward and down
    o['stem']=rev([(0,3),(.95,3),(.95,16.4),(0,16.4)])+rev([(0,16.2),(2.45,16.2),(2.6,17.3),(0,17.3)])
    def boss(a,R,z,r,br,ring,down=12):
        n=at(a)*np.cos(np.radians(down))-[0,0,np.sin(np.radians(down))]; c=at(a)*R+[0,0,z]
        return ball(c,r)+along(c+n*r*.72,n,.5,ring)+ball(c+n*(r*.72+.2),br)
    o['cluster 5']=M.batch_boolean([boss(a,2.65,13.1,1.75,1.08,1.66) for a in (-42,25,104,176,-112)],m3d.OpType.Add)
    o['cluster 4']=M.batch_boolean([boss(a,1.15,8.95,1.4,.98,1.45) for a in (-3,82,172,-96)],m3d.OpType.Add)
    o['cluster 3']=M.batch_boolean([ball(at(a)*1.4+[.25,0,5.75],1.22) for a in (-52,68,188)],m3d.OpType.Add)
    d=[along(at(-10)*3.35+[0,0,15.0],at(-10)+[0,0,.1],1.3,1.1),along(at(4)*2.3+[0,0,6.75],at(4)+[0,0,.1],1.3,.75)]; o['discs']+=d[0]+d[1]
    f=ball([.38,0,3.25],1.22)+rev([(0,1.0),(1.1,1.0),(1.15,2.2),(0,2.2)]).translate([.42,0,0])
    for k in range(6): f+=ball(at(60*k+30)*1.0+[.42,0,.95],.33,24)
    for k in range(3): f+=ball(at(120*k-60)*.55+[.42,0,.3],.33,24)
    o['drop']=f+ball([.42,0,-.5],.5,32)+rev([(0,-.5),(.45,-.5),(.8,1.1),(0,1.1)]).translate([.42,0,0])
    return o
TURN=np.array([[1,0,0,0],[0,0,1,0],[0,-1,0,0]],float)
TALL=70.0                                  # ordered: the museum gives no size


def form():
    w=M.batch_boolean(list(build().values()),m3d.OpType.Add); b=w.bounding_box(); q=TALL/(b[5]-b[2])
    g=w.translate([0,0,-b[2]]).scale([q,q,q]).transform(TURN).to_mesh()
    return trimesh.Trimesh(g.vert_properties[:,:3],g.tri_verts)


if __name__=='__main__':
    t=form(); t.export(sys.argv[1]); print('height',np.round(np.ptp(t.vertices[:,1]),2),'g in 21k',round(t.volume*17.06e-3,2))
