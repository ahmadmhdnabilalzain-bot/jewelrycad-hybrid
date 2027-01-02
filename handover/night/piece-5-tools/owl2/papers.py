# every paper of the owl from the SIGNED files: packs, sheet, close-ups. run after signing
import sys,glob,pickle,shutil,dataclasses,os; R='/home/user/jewelrycad-hybrid'; S='/tmp/claude-0/s/018418017433/scratchpad/'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import build as b,traced,trimesh,numpy as np; from pathlib import Path; from PIL import Image; from bench import judging,look,finish
D=R+'/agent/pieces/met238030/'; J=D+'judge/'; PH=S+'photos/DP-12990-011.jpg'; photo=Image.open(PH).convert('RGB')
for w,v in (('standard','standard'),('light','lightweight')):
    p=pickle.load(open(S+f'owl2/full_{w}.pkl','rb')); stl=glob.glob(f'{R}/data/proof/signed/met238030/{v}/*.stl')[0]; t=trimesh.load(stl)
    print(v,'signed',round(t.volume*.0155,3),'g, my build',round(p.metal.volume*.0155,3),t.is_watertight,t.body_count,t.extents.round(2),'pin failures',p.order.pin.failures(t,18),flush=True)
    o=S+f'pack/owl3_{v}'; judging.pack(PH,p,o,size=1200,written=stl)
    for f in (('A','B','C') if w=='standard' else ('B',)): shutil.copy(f'{o}/{f}.jpg',J+(f if w=='standard' else 'B_light')+'.jpg')
    shutil.copy(f'{R}/data/proof/signed/met238030/{v}/met238030_spec.pdf',J+f'spec_{v}.pdf')
p=pickle.load(open(S+'owl2/full_standard.pkl','rb')); q=dataclasses.replace(p,metal=p.as_set,as_set=None)
def shot(box,n,size=1100):
    i=Image.open(look._draw(dataclasses.replace(q,camera=b.the_camera(box)),('photo',),S+'owl2/y'+n,size,room='tent')['photo']).convert('RGBA'); W=Image.new('RGBA',i.size,(150,150,150,255)); W.alpha_composite(i); return W.convert('RGB')
e=np.array(traced.EARS[1]); lo=e.min(0)-60; w=int(max(e.max(0)+60-lo)); 
for n,box in (('ear',(int(lo[0]),int(lo[1]),int(lo[0])+w,int(lo[1])+w)),('beak',(1600,1380,2320,2450)),('feathers',(1150,1900,1850,2600))):
    i=shot(box,n); O=Image.new('RGB',(i.width*2+8,i.height)); O.paste(photo.crop(box).resize(i.size,3),(0,0)); O.paste(i,(i.width+8,0)); O.save(J+f'close_{n}.jpg',quality=88); print(n,O.size,flush=True)
i=shot((0,0,*traced.SIZE),'whole',1488); g=i; g.thumbnail((744,744)); a=photo.resize(g.size,3); v=Image.open(J+'B.jpg'); v.thumbnail((1500,1500))
o=Image.new('RGB',(1500,g.height+v.height),'white'); o.paste(a,(0,0)); o.paste(g,(756,0)); o.paste(v,(0,g.height)); o.save(D+'sheet.jpg',quality=85); print('sheet',o.size)
