import sys,pickle,dataclasses; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import build as m,numpy as np; from bench import look; from PIL import Image
S='/tmp/claude-0/s/018418017433/scratchpad/'; J=R+'/agent/pieces/met238030/judge/'; p0=pickle.load(open(S+'owl2/full_standard.pkl','rb'))
V={'left':(1260,1210,1920,1870),'right':(2000,1210,2660,1870)}
def shot(p,name):
    i=Image.open(look._draw(p,('photo',),S+'owl2/z'+name,1100,room='tent')['photo']).convert('RGBA'); W=Image.new('RGBA',i.size,(150,150,150,255)); W.alpha_composite(i); return W.convert('RGB')
for n,B in V.items():
    c=m.the_camera(B); a=shot(dataclasses.replace(p0,camera=c,metal=p0.metal,as_set=None,stones=[],findings=()),'c'+n); s=shot(dataclasses.replace(p0,camera=c,metal=p0.as_set,as_set=None),'s'+n)
    ph=Image.open(S+'photos/DP-12990-011.jpg').convert('RGB').crop(B).resize(a.size,Image.LANCZOS); O=Image.new('RGB',(a.width*3+16,a.height))
    for k,i in enumerate((ph,a,s)): O.paste(i,(k*(a.width+8),0))
    O.save(J+f'close_eye_{n}.jpg',quality=90); print(n,O.size,flush=True)
B=(1160,1000,2760,2000); i=shot(dataclasses.replace(p0,metal=p0.as_set,as_set=None,camera=m.the_camera(B)),'face'); ph=Image.open(S+'photos/DP-12990-011.jpg').convert('RGB').crop(B).resize(i.size,Image.LANCZOS); O=Image.new('RGB',(i.width*2+8,i.height)); O.paste(ph,(0,0)); O.paste(i,(i.width+8,0)); O.save(J+'close_face.jpg',quality=90); print(O.size)
import inspect; print(inspect.getsource(look)[:0]); print(look.VIEWS)
