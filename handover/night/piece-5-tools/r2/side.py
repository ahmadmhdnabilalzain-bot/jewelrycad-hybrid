import sys,numpy as np; S='/tmp/claude-0/s/018418017433/scratchpad/'; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met450957']
import build as b; from bench import look; from bench.camera import Camera; from PIL import Image; import trimesh
m=trimesh.load(sys.argv[1]); tag=sys.argv[2]
for name,crop,out in (('sf48-154-10a.jpg',(150,280,750,1060),'head'),('sf48-154-10c.jpg',None,'side'),('48.154.10.jpg',None,'old')):
    c=b.OTHER_CAMERAS[name]; cam=Camera(**{**c,'rot':np.array(c['rot'])}); ph=Image.open(S+'photos/'+name).convert('RGB'); crop=crop or (0,0,*ph.size)
    i=Image.open(look.render(m,[],cam,S+'r2/v',views=('photo',),size=2000)['photo']).convert('RGBA'); f=Image.new('RGB',i.size,(18,18,18)); f.paste(i,(0,0),i); k=i.width/c['width']
    a=f.crop([round(v*k) for v in crop]); p=ph.crop(crop).resize(a.size,3); O=Image.new('RGB',(a.width*2+8,a.height)); O.paste(p,(0,0)); O.paste(a,(a.width+8,0)); O.thumbnail((2400,1500)); O.save(S+f'r2/{tag}_{out}.jpg',quality=90); print(out,O.size)
