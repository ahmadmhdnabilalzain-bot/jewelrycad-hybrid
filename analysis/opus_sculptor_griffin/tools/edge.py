# a known ledge (.3 mm, square) and a known edge (two flats, 120 degrees) through each step of the chain, on the clay's own .1 mm cells
import numpy as np, trimesh
from scipy import ndimage as nd
from core import Field
from solid import field
h=.1; x=np.arange(-3,3+h/2,h); y=np.arange(-1.5,1.5+h/2,h); z=np.arange(-1,1+h/2,h); X=np.stack(np.meshgrid(x,y,z,indexing='ij'),-1); a=.037    # corner off the grid
def ledge(p): # solid below y = 0 for x<a, below -.3 for x>a
    u,v=p[...,0]-a,p[...,1]; q1=np.maximum(v,u); d1=np.where((u>0)&(v>0),np.hypot(u,v),q1); return np.minimum(d1,v+.3)
def roof(p):
    s,c=np.sin(np.pi/6),np.cos(np.pi/6); u,v=p[...,0]-a,p[...,1]; return np.maximum(v*c+u*s,v*c-u*s)
from scipy.interpolate import RegularGridInterpolator as RG
def skin(f):
    t=np.arange(-2.,2.,.01); yy=np.arange(-1.4,1.4,.005); g=RG((x,y),f[:,:,len(z)//2]); P=np.stack(np.meshgrid(t,yy,indexing='ij'),-1); v=g(P); k=len(yy)-1-(v[:,::-1]<0).argmax(1); return t,yy[k]
def report(n,L,Rf):
    t,s=skin(L); hi,lo=np.median(s[t<-1.2]),np.median(s[t>1.2]); w=(hi-lo); i=np.where(s<hi-.1*w)[0][0]; j=np.where(s<hi-.9*w)[0][0]; steep=np.degrees(np.arctan(np.abs(np.gradient(s,t)).max()))
    t,r=skin(Rf); m=np.abs(t-a)>1.; top=-abs(0)*0; ideal=-np.abs(t-a)*np.tan(np.pi/6); off=np.median((r-ideal)[m]); gap=-(r-ideal-off)[np.abs(t-a)<.05].min(); rad=gap/(1/np.cos(np.pi/6)-1)
    print(f'{n:52s} ledge {w:.2f} high, spread over {t[j]-t[i]:.2f} mm, steepest {steep:.0f} deg | edge lies {gap:.3f} low = radius {rad:.2f} mm')
g=lambda f,mm: nd.gaussian_filter(f,mm/h)
L,Rf=ledge(X),roof(X); report('as made, on .1 mm cells',L,Rf)
report('skin evened .11 (after the rolls)',g(L,.11),g(Rf,.11)); report('mass evened .2 + .11 (cheeks, neck, jaw)',g(g(L,.2),.11),g(g(Rf,.2),.11))
report('  the same, seen in the pictures (+ .1 for the slopes)',g(g(g(L,.2),.11),.1),g(g(g(Rf,.2),.11),.1)); report('no evening, seen in the pictures',g(L,.1),g(Rf,.1))
report('brow band pass .13',g(L,.13),g(Rf,.13)); report('bags pass .6 + .11',g(g(g(L,.2),.6),.11),g(g(g(Rf,.2),.6),.11))
print('mended:'); report('masses: cut edge evened .06, nothing after',g(L,.06),g(Rf,.06)); report('  seen in the pictures, slopes evened .1',g(g(L,.06),.1),g(g(Rf,.06),.1)); report('  seen in the pictures, slopes evened .05',g(g(L,.06),.05),g(g(Rf,.06),.05))
