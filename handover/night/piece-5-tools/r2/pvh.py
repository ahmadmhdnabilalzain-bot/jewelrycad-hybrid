import sys,numpy as np,dataclasses; S='/tmp/claude-0/s/018418017433/scratchpad/'; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met450957']
import build as b,trimesh; from bench import forms,look; from bench.camera import Camera; from PIL import Image
box={'head':[[8.5,-6.2,4],[15,6.2,14.5]],'low':[[2,-9,-14],[16,9,6]],'all':[[2,-12,-14],[16,12,14.8]]}[sys.argv[1]]; step=float(sys.argv[2])
if sys.argv[1]=='low': w=b.graved(b.band())
else:
    top=b.table()+b.table_edges(); w=b.graved(b.band())+top+b.graved(b.figure(1),top)
for d in (935,958,985): q=b.on_shield(1,[(450,d)])[0]; print(d,'phi',np.degrees(np.arctan2(q[0],-q[2])).round(1))
m=b.polished(forms.mesh(w,step,box)); m.vertices[:,1]*=b.ALONG_FINGER; print(len(m.faces))
out=[]
for name,(crop) in {'sf48-154-10a.jpg':{'head':(200,280,720,720),'low':(300,640,680,1060),'all':(150,280,750,1060)}[sys.argv[1]]}.items():
    c=b.OTHER_CAMERAS[name]; cam=Camera(**{**c,'rot':np.array(c['rot'])})
    i=Image.open(look.render(m,[],cam,S+'r2/v',views=('photo',),size=2000)['photo']).convert('RGBA'); f=Image.new('RGB',i.size,(18,18,18)); f.paste(i,(0,0),i)
    k=i.width/c['width']; ph=Image.open(S+'photos/'+name).convert('RGB'); a=f.crop([round(v*k) for v in crop]); p=ph.crop(crop).resize(a.size,3); O=Image.new('RGB',(a.width*2+8,a.height)); O.paste(p,(0,0)); O.paste(a,(a.width+8,0)); O.save(S+f'r2/pv_{sys.argv[1]}.jpg',quality=90); print(O.size)
