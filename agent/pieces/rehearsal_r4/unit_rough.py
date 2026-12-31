"""r4: first rough of the repeating beast head. a along the ring to the beak, u outwards, q across; mirror in q.
Run: python unit_rough.py <folder for unit.png>. A sketch for places and sizes; the build does not use it."""
import sys; from pathlib import Path; R=str(Path(__file__).resolve().parents[3])+'/'; S=sys.argv[1].rstrip('/')+'/'; sys.path[:0]=[R+'engine',R+'agent/pieces/rehearsal_r5']
import numpy as np, lions, seats
lions.STEP=.08; lions.LOW,lions.HIGH=np.array([-3.,-2.,-10.]),np.array([15.,11.,10.])
c=lions.Clay(); P=c.p; A,U=5.6,6.7
def skin(a,psi,lift=0):
    t=np.radians(psi); return np.array([a,(A+lift)*np.cos(t),(U+lift)*np.sin(t)])
k0=np.hypot(P[...,1]/A,P[...,2]/U); c.f=np.maximum((k0-1)*A,np.maximum(-2.4-P[...,0],P[...,0]-14.4))
both=lambda f:[f(s) for s in (1,-1)]
def dome(a,psi,r,lift=0,k=.15,yaw=0):
    n=skin(a,psi,1)-skin(a,psi); n/=np.linalg.norm(n); t=np.array([1.,0,0]); s=np.cross(n,t); y=np.radians(yaw)
    M=np.column_stack([np.cos(y)*t+np.sin(y)*s,n,-np.sin(y)*t+np.cos(y)*s]); c.add(c.ellipsoid(skin(a,psi,lift),r,M),k); return M
# crest: a hooked beak over the middle, its two flames rolled up at the sides
dome(9.6,0,(2.6,1.7,2.3),.1); dome(11.6,0,(2.0,1.3,1.2),.6,.5)
def side(s):
    c.roll([skin(12.6,3*s,.8),skin(11,14*s,.6),skin(9.6,25*s,.5),skin(8.6,33*s,.5),skin(9.0,40*s,.4)],.62,.1,ends=(.3,.9))
    # rolled horn: shells one over the other, a knob on the last
    for a,r,l in ((2.6,(2.3,2.3,2.7),.0),(3.7,(2.1,2.3,2.35),.5),(4.8,(1.8,2.1,2.0),.95)): dome(a,25*s,r,l,.04)
    dome(6.3,25*s,(1.55,1.7,1.6),1.5,.05)
    # feathered collar behind the horn
    for t in np.linspace(-70,70,17):
        x,z=2.6-3.3*np.cos(np.radians(t)),3.7*np.sin(np.radians(t)); x2,z2=2.6-4.3*np.cos(np.radians(t)),4.7*np.sin(np.radians(t)); q=lambda z:25*s+z*8.6
        c.roll([skin(x,q(z),.1),skin(x2,q(z2),.0)],.27,.12,.05)
    # eye: a cross-hatched almond with a feathered lid
    M=dome(10.2,66*s,(3.0,1.25,1.95),.1,.08,yaw=-22*s)
    for sh in (-1.2,-.6,0,.6,1.2):
        for d in ((1,.0),(0,1)):
            m=np.array(d); w=np.array([-d[1],d[0]]); L=np.sqrt(max(0,1-(sh*1.55 if d[0]==0 else sh)**2/(3.0 if d[0]==0 else 1.75)**2))*(2.6 if d[0] else 1.6)
            g=[M@np.array([0,1.2,0])+skin(10.2,66*s,.1)+M[:,0]*(m[0]*t*L+w[0]*sh*1.55)+M[:,2]*(m[1]*t*L+w[1]*sh) for t in (-1,-.5,0,.5,1)]
            c.roll(g,.13,.0,.05,dig=True)
    rim=lambda f,t:skin(10.2,66*s,.1)+M[:,0]*3.0*f*np.cos(t)+M[:,2]*1.95*f*np.sin(t)
    c.roll([rim(1.13,t) for t in np.linspace(0,2*np.pi*.97,15)],.2,.08,.05)
    for t in np.linspace(.15*np.pi,1.05*np.pi,17)*s: c.roll([rim(1.25,t),rim(1.55,t+.06)],.26,.1,.05)
    # flank: beads, a two-lobed leaf and a volute
    for a,p,r in ((6.4,58,.75),(5.6,92,.8),(11.9,104,.95),(7.6,100,.8),(1.2,62,.6)): dome(a,p*s,(r,r,r),.15,.05)
    dome(3.3,68*s,(2.2,.75,.85),.1,.05,yaw=12*s); dome(3.3,79*s,(2.2,.75,.85),.1,.05,yaw=-12*s)
    a0,p0=3.4,108
    c.roll([skin(a0+(.5+1.7*t)*np.cos(5.6*t),(p0+(.5+1.7*t)*np.sin(5.6*t)*8.6)*s,.1) for t in np.linspace(0,1,12)],.55,.12,.05,ends=(.9,.5))
both(side)
# ribbed leaf between the horns
dome(3.4,0,(3.2,.9,1.5),.3,.1)
for z in (-1.0,-.6,-.2,.2,.6,1.0): c.roll([np.array([a,7.2,z*(1.25-.09*a)]) for a in (.6,2,3.5,5,6.2)],.11,0,.04,dig=True)
m=c.solid(); print(m.num_tri(),np.round(m.bounding_box(),1)); T=seats.manifold_to_trimesh(m)
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy.interpolate import griddata
n=np.array(T.face_normals); ce=T.triangles_center; fig,ax=plt.subplots(1,2,figsize=(18,10))
for x,(tt,view) in zip(ax,(('from outside',(0,1,0)),('from the flank',(0,.35,.94)))):
    v=np.array(view,float); v/=np.linalg.norm(v); r=np.array([1.,0,0]); up=np.cross(r,v); C=np.c_[ce@r,ce@up]; d=ce@v; o=np.argsort(d); o=o[(n@v)[o]>0]
    l=np.array([-.45,0,0])+.75*v-.5*up; l/=np.linalg.norm(l); h=(l+v)/np.linalg.norm(l+v); sh=np.clip(n@l,0,1)*.6+np.clip(n@h,0,1)**25*.5+.1
    from matplotlib.collections import PolyCollection
    V=T.triangles[o]; x.add_collection(PolyCollection(np.stack([V@r,V@up],-1),facecolors=plt.cm.copper(np.clip(sh[o],0,1)),edgecolors='face',lw=.2)); x.autoscale(); x.set_aspect('equal'); x.set_title(tt)
plt.tight_layout(); plt.savefig(S+'unit.png',dpi=65)
