"""o2.py TAG [step]: r3's outline on the big photo in both views."""
import sys; S='/tmp/piece8'; sys.path[:0]=['engine','tools','agent/pieces/rehearsal_r3']
import build as B,clay_pair as C,numpy as np,trimesh; from PIL import Image
from scipy import ndimage
if len(sys.argv)>2: m=B.earring(False,float(sys.argv[2])); m.export(f'{S}/h0.ply'); print('pair g',round(2*m.volume*.0155,3))
m=trimesh.load(f'{S}/h0.ply'); big=Image.open(S+'/photos/r3big.jpg').convert('RGB'); q=big.size[0]/900; k=3; out=[]
for n,cam in B.cameras().items():
    uv=np.asarray(cam.project(m.vertices)[0]); lo,hi=uv.min(0)-14,uv.max(0)+14; b=[*lo,*hi]; size=tuple(int(x) for x in (hi-lo)*k); to=lambda u:(u-lo+.5)*k-.5
    c=np.asarray(C.drawn(m,cam,to,size[::-1])[0].convert('L'))<255; x=np.asarray(big.crop([int(q*t) for t in b]).resize(size,3)).astype(float)
    g=(x.max(2)-x.min(2)>28)|(x.mean(2)>95); g=ndimage.binary_closing(g,iterations=3); g=ndimage.binary_opening(g,iterations=3); L,_=ndimage.label(g); ov=np.bincount(L[c],minlength=L.max()+1); ov[0]=0; g=L==ov.argmax()
    print(n,'px/mm',round(cam.px_per_mm,1),'overlap',round((g&c).sum()/(g|c).sum(),3))
    e=c&~ndimage.binary_erosion(c,iterations=1); y=np.clip(x*1.4+20,0,255); y[e]=[255,0,0]; out.append(Image.fromarray(y.astype(np.uint8)))
w=Image.new('RGB',(sum(i.size[0] for i in out)+10,max(i.size[1] for i in out))); w.paste(out[0],(0,0)); w.paste(out[1],(out[0].size[0]+10,0)); w.save(S+f'/o2{sys.argv[1]}.png'); print(w.size)
