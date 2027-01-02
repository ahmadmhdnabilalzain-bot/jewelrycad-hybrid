"""photo | clay | raking light, unrolled. fl.py OUT s0 v0 s1 v1 [scale] [light]"""
import sys; S='/tmp/piece8'; sys.path[:0]=['engine','agent/pieces/scrollband','tools']
import numpy as np, build as B, clay_pair as C, trimesh, os
from PIL import Image
ph=S+'/photos/scrollband.input.png'; B.own_photo(ph,B.MARK); box=[float(x) for x in sys.argv[2:6]]; k=int(sys.argv[6]) if len(sys.argv)>6 else 300
m,_=B.castings('light' in sys.argv); m.export(S+'/sb.ply'); cam=B.camera_of(ph); print(len(m.faces),round(m.volume*.0155,3))
a=C.flat(ph,m,cam,B.FIELD,box,k); C.LIGHT=np.array([2.2,.6,-.2]); b=C.flat(ph,m,cam,B.FIELD,box,k)[1]
i=[*a,b]; w,h=i[0].size; o=Image.new('RGB',(3*w+16,h),'red'); [o.paste(x,(j*(w+8),0)) for j,x in enumerate(i)]; o.save(sys.argv[1]); print(o.size)
