"""How cameras.json was found (run once, kept as the record): the old build's two cameras, scaled and shifted until the old
build's silhouette lies on its own render in agent/pieces/met446732/sheet.jpg. Needs, in the folder it is run from,
small.stl: the old build's metal simplified to about 40k faces. Writes cams.json there. The paths are this repository's
in a cloud session; edit them elsewhere."""
import sys, json, numpy as np, trimesh
from PIL import Image, ImageDraw
from scipy.optimize import minimize
sys.path.insert(0,'/home/user/jewelrycad-hybrid/engine'); sys.path.insert(0,'/home/user/jewelrycad-hybrid/agent/pieces/met446732')
import build as B
sheet=np.asarray(Image.open('/home/user/jewelrycad-hybrid/agent/pieces/met446732/sheet.jpg').convert('RGB')).astype(float)
metal=trimesh.load('small.stl')
out={}
for name,(y0,y1),cam,start in (('view1',(539,770),B.view_1(),(.47,260,130)),('view2',(1098,1308),B.view_2(),(.33,260,110))):
    ren=sheet[y0:y1, 531:1059]
    ph=sheet[y0:y1, 0:527]
    bg=np.median(np.concatenate([ren[:3].reshape(-1,3), ren[-3:].reshape(-1,3)]),0)
    bg=np.array([207,202,198.])
    mask=(np.abs(ren-bg).sum(-1)>18)[:, :527]
    Image.fromarray((mask*255).astype(np.uint8)).save(f'mask_{name}.png')
    u,_=cam.project(metal.vertices); faces=metal.faces
    # reference point of the model: middle of the head pair in the photo
    ctr=u[(metal.vertices[:,1]>18)].mean(0)
    def model(p):
        k,cx,cy=p
        v=(u-ctr)*k+[cx,cy]
        im=Image.new('1',(527,y1-y0)); d=ImageDraw.Draw(im)
        t=v[faces]
        lo=t.min(1); hi=t.max(1)
        t=t[(hi[:,0]>0)&(hi[:,1]>0)&(lo[:,0]<527)&(lo[:,1]<y1-y0)]
        for q in t[::1]: d.polygon([tuple(z) for z in q], fill=1)
        return np.asarray(im)
    def loss(p):
        m=model(p); return 1-(m&mask).sum()/(m|mask).sum()
    # coarse search
    best=None
    for k in np.arange(start[0]*.7,start[0]*1.4,start[0]*.08):
        for dx in range(-60,61,30):
            for dy in range(-60,61,30):
                p=(k,start[1]+dx,start[2]+dy); l=loss(p)
                if best is None or l<best[0]: best=(l,p)
    print(name,'coarse',best)
    r=minimize(loss,best[1],method='Nelder-Mead',options={'initial_simplex':np.array([best[1]])+np.array([[0,0,0],[.02,0,0],[0,8,0],[0,0,8]]),'xatol':1e-3,'fatol':1e-5})
    k,cx,cy=r.x
    print(name,'iou',1-r.fun,r.x)
    # crop camera: crop px = k (view px - ctr) + c
    cx2=k*(cam.cx-ctr[0])+cx; cy2=k*(cam.cy-ctr[1])+cy
    out[name]=dict(rot=np.asarray(cam.rot).tolist(), dist=cam.dist, focal=cam.focal*k, cx=cx2, cy=cy2, width=527, height=y1-y0, overlap=1-float(r.fun), band={}, k=k, o=[float(ctr[0]-cx/k), float(ctr[1]-cy/k)])
    Image.fromarray(ph.astype(np.uint8)).save(f'photo_{name}.png')
    m=model(r.x); over=ph.copy(); over[m & ~mask]=(0,0,255); over[mask & ~m]=(255,0,0)
    edge=m & ~np.roll(m,1,0) | m & ~np.roll(m,1,1) | m & ~np.roll(m,-1,0) | m & ~np.roll(m,-1,1)
    o=ph.copy(); o[edge]=(0,255,0); Image.fromarray(o.astype(np.uint8)).resize((1054,(y1-y0)*2)).save(f'over_{name}.png')
json.dump(out,open('cams.json','w'),indent=1)
