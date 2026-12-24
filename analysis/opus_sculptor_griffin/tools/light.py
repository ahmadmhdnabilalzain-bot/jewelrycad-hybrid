# the museum's light read off the photo: brightness against the clay's own slopes, with one ear left out; then that ear is looked at under that light   light.py clay.npz F out.png
import sys, numpy as np
from PIL import Image
from scipy import ndimage as nd
from core import Field
from places import C, lines
from see import cast, sky
z=np.load(sys.argv[1]); F=Field(z['f'],float(z['step']),z['lo'])
FILE=dict(F='front',R='right',L='left',B='back'); s=.2
def look(v):
    im=Image.open(f'photos/{FILE[v]}.jpg').convert('RGB'); box=(0,0,im.width,im.height); T,X,D=cast(F,C[v],box,s); hit=np.isfinite(T); hit=nd.binary_erosion(hit,iterations=4)
    p=X[hit]; q=nd.spline_filter(nd.gaussian_filter(F.f,1.),output=np.float32); at=(p-F.lo)/F.step
    n=np.stack([nd.map_coordinates(q,(at+d).T,order=3,prefilter=False)-nd.map_coordinates(q,(at-d).T,order=3,prefilter=False) for d in np.eye(3)],1); n/=np.linalg.norm(n,axis=1,keepdims=True)
    g=np.asarray(im.resize((T.shape[1],T.shape[0]),Image.LANCZOS),float)/255; g=nd.gaussian_filter((g@[.3,.59,.11])**2.2,2)[hit]
    return p,n@C[v].R.T,sky(F,p,n),g,hit,np.argwhere(hit)[:,::-1]/s
def basis(n,o): x,y,w=n.T; return np.stack([np.ones(len(n)),x,y,w,x*y,y*w,x*w,x*x-y*y,3*w*w-1],1)*(.3+.7*o)[:,None]
for v in sys.argv[2]:
    p,n,o,g,hit,px=look(v); ear=(p[:,2]>3.)&(p[:,1]>3.2)&(p[:,0]>-9); mouth=(p[:,1]<-1.5)&(o<.35); use=~ear&~mouth; print(v,'places',len(p),'left ear left out',int(ear.sum()))
    best=(9,)
    for el in np.radians(np.arange(-80,90,10)):
        for az in np.radians(np.arange(-180,180,10)):
            d=np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)]); A=np.stack([(.3+.7*o),np.clip(n@d,0,1)*(.3+.7*o)],1); c,*_=np.linalg.lstsq(A[use],g[use],rcond=None); e=np.sqrt(np.mean((A[use]@c-g[use])**2)); best=min(best,(e,el,az,*c)) if c[1]>0 else best
    d=np.array([np.sin(best[2])*np.cos(best[1]),np.sin(best[1]),np.cos(best[2])*np.cos(best[1])]); print('  one lamp + even light: from (right, up, to us)',d.round(2),'even %.3f lamp %.3f'%best[3:],'miss %.3f of spread %.3f'%(best[0],g[use].std()))
    B=basis(n,o); w=np.linalg.lstsq(B[use],g[use],rcond=None)[0]; m=B@w; print('  soft light from everywhere: miss %.3f'%np.sqrt(np.mean((m-g)[use]**2)),'coefficients',w.round(3))
    th=np.linspace(-90,90,7); print('  brightness of a face turned up/down (deg:value)',[(int(a),round(float((basis(np.array([[0,np.sin(np.radians(a)),np.cos(np.radians(a))]]),np.ones(1))@w)[0]),2)) for a in th])
    old=.12+sum(k*np.clip(n@(np.array(d)/np.linalg.norm(d)),0,1) for k,d in ((.44,(-.3,.74,.6)),(.3,(.1,.2,1.)),(.18,(.75,.15,.65)))); old*=(.45+.55*o)
    lamp=best[3]*(.3+.7*o)+best[4]*np.clip(n@d,0,1)*(.3+.7*o)
    if v=='F':
        for name,at in (('left ear floor',(1372,1042)),('right ear floor',(2744,1035))):
            k=np.hypot(*(px-at).T)<60; print('  ',name,'slope (right, up, to us)',np.median(n[k],0).round(2),'open sky %.2f'%np.median(o[k]),'| photo %.3f  lamp %.3f  soft %.3f'%tuple(np.median(a[k]) for a in (g,lamp,m)),'| against the face\'s median: photo %.2f lamp %.2f soft %.2f old light %.2f'%tuple(np.median(a[k])/np.median(a[use]) for a in (g,lamp,m,old**2.2)))
    im=[]
    for a in (g,m,lamp,(old*.9)**2.2):
        k=np.ones(hit.shape); k[hit]=np.clip(a/np.percentile(g,97),0,1)**(1/2.2); im.append(k)
    Image.fromarray((np.concatenate(im,1)*255).astype(np.uint8)).save(sys.argv[3])
