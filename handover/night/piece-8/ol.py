"""r3: lower right outline, photo against build: px outward (+ ours stands out) along rays from the bulb's middle."""
import sys; S='/tmp/piece8'; sys.path[:0]=['engine','tools','agent/pieces/rehearsal_r3']
import build as B,clay_pair as C,numpy as np,trimesh; from PIL import Image
from scipy import ndimage
light=sys.argv[1]
if len(sys.argv)>2: m=B.earring(light=='1',float(sys.argv[2])); m.export(f'{S}/h{light}.ply')
m=trimesh.load(f'{S}/h{light}.ply'); cam=B.cameras()['L']; b=(250,380,440,560); k=4
size=(190*k,180*k); to=lambda uv:(uv-[b[0],b[1]]+.5)*k-.5
c=np.asarray(C.drawn(m,cam,to,size[::-1])[0].convert('L'))<255
big=Image.open(S+'/photos/r3big.jpg'); q=big.size[0]/900; p=np.asarray(big.crop([int(q*x) for x in b]).resize(size,3).convert('RGB')).astype(float)
g=(p.max(2)-p.min(2)>28)|(p.mean(2)>95); g=ndimage.binary_opening(ndimage.binary_closing(g,iterations=4),iterations=4); L,n=ndimage.label(g); g=ndimage.binary_fill_holes(L==np.argmax(np.bincount(L.ravel())[1:])+1)
o=np.array([340,480.]); 
for a in range(-50,100,8):
    w=np.array([np.cos(np.radians(a)),np.sin(np.radians(a))]); r=np.arange(0,110,.25); xy=((o+r[:,None]*w-[b[0],b[1]])*k).astype(int); ok=((xy>=0)&(xy<[size[0],size[1]])).all(1); xy=xy[ok]; e=[r[ok][np.flatnonzero(M[xy[:,1],xy[:,0]])].max(initial=0) for M in (g,c)]
    print(a,'photo',e[0],'ours',e[1],'diff',round(e[1]-e[0],1),'at',(o+e[0]*w).round(0))
im=np.stack([g*255,c*255,g*255],-1).astype(np.uint8); Image.fromarray(im).save(S+'/ol.png')
e=c&~ndimage.binary_erosion(c,iterations=2); x=np.asarray(big.crop([int(q*x) for x in b]).resize(size,3).convert('RGB')).copy(); x=np.clip(x.astype(float)*1.5+25,0,255).astype(np.uint8); x[e]=[255,0,0]; Image.fromarray(x).resize((1520,1440)).save(S+'/ol.png')
