import sys,pickle,dataclasses; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import build as m,traced; from bench import look; from PIL import Image
S='/tmp/claude-0/s/018418017433/scratchpad/'; p0=pickle.load(open(S+'owl2/full_standard.pkl','rb')); import numpy as np
e=np.array(traced.EARS[0]); lo=e.min(0)-60; hi=e.max(0)+60; w=int(max(hi-lo)); B={'ear':(int(lo[0]),int(lo[1]),int(lo[0])+w,int(lo[1])+w),'eye':(1260,1210,1920,1870),'spot':(2450,1690,2870,2110)}
for n,b in [(sys.argv[1],B[sys.argv[1]])]:
    i=Image.open(look._draw(dataclasses.replace(p0,metal=p0.as_set,as_set=None,camera=m.the_camera(b)),('photo',),S+'owl2/q'+n,1000,room='tent')['photo']).convert('RGBA'); W=Image.new('RGBA',i.size,(150,150,150,255)); W.alpha_composite(i)
    ph=Image.open(S+'photos/DP-12990-011.jpg').convert('RGB').crop(b).resize(i.size,3); O=Image.new('RGB',(i.width*2+8,i.height)); O.paste(ph,(0,0)); O.paste(W.convert('RGB'),(i.width+8,0)); O.save(S+f'owl2/look_{n}.jpg',quality=88); print(n,b,O.size,flush=True)
