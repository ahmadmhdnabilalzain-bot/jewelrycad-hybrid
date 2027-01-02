# hp.py OUT light x0 y0 x1 y1 [step]: one earring (not the pair) in the left camera, big photo | clay | raking
import sys; S='/tmp/piece8'; sys.path[:0]=['engine','tools','agent/pieces/rehearsal_r3']
import build as B, clay_pair as C, trimesh, numpy as np; from PIL import Image
out,light,*b=sys.argv[1:7]; b=list(map(float,b)); step=float(sys.argv[7]) if len(sys.argv)>7 else .05
ply=f'{S}/h{light}.ply'
if step: m=B.earring(light=='1',step); m.export(ply); print('g pair',round(2*m.volume*.0155,3),'faces',len(m.faces),'bodies',m.body_count)
m=trimesh.load(ply); cam=B.cameras()['L']; k=8
size=int((b[2]-b[0])*k),int((b[3]-b[1])*k); to=lambda uv:(uv-[b[0],b[1]]+.5)*k-.5
big=Image.open(S+'/photos/r3big.jpg'); q=big.size[0]/900
im=[big.crop([int(q*x) for x in b]).resize(size,3),C.drawn(m,cam,to,size[::-1])[0]]; C.LIGHT=np.array(C.RAKING); im.append(C.drawn(m,cam,to,size[::-1])[0])
w=Image.new('RGB',(3*size[0]+20,size[1]),'red'); [w.paste(x,(i*(size[0]+10),0)) for i,x in enumerate(im)]; w.save(out)
