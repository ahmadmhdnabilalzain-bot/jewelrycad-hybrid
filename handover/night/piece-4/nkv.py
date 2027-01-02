"""nkv.py pickle out [n]: five true views; row 1 neck large, row 2 whole bird body"""
import sys,pickle,numpy as np;import os;S=os.environ['SCRATCH'].rstrip('/')+'/';sys.path[:0]=['engine','agent/pieces/rehearsal_r2']
from PIL import Image,ImageDraw,ImageFont
from bench import look
from bench.camera import Camera
def cam(at,frm,up,wide,px):
    at,f,up=(np.array(v,float) for v in (at,frm,up));f/=np.linalg.norm(f);r=np.cross(up,f);r/=np.linalg.norm(r);u=np.cross(f,r)
    d=400.;rot=np.array([r,u,f]);q=rot@at;foc=px/wide*(d-q[2]);return Camera(rot,d,foc,px/2-q[0]*px/wide,px/2+q[1]*px/wide,px,px)
V=[('front',(0,0,1),(0,1,0)),('its right side (left in the photo)',(-1,0,0),(0,1,0)),('its left side',(1,0,0),(0,1,0)),('from above',(.05,1,.25),(0,0,-1)),('back',(0,0,-1),(0,1,0))]
def sheet(metal,extras,out,px=1000,rows=((( 2,2.5,.6),15),((0,-5,0),34)),pick=None):
    ims=[];W=[v for i,v in enumerate(V) if pick is None or i in pick]
    for r,(at,wide) in enumerate(rows):
        for i,(n,f,u) in enumerate(W):
            q=look.render(metal,[],cam(at,f,u,wide,px),f'{S}nkv/{r}{i}','yellow',views=('photo',),size=px,samples=16,extras=extras)
            ims.append(look.on_white(Image.open(q['photo'])).convert('RGB'))
    o=Image.new('RGB',(px*len(W),(px+50)*len(rows)),'white');d=ImageDraw.Draw(o);t=ImageFont.load_default(36)
    for k,im in enumerate(ims):x,y=k%len(W)*px,k//len(W)*(px+50);o.paste(im,(x,y+50));d.text((x+10,y+4),W[k%len(W)][0],fill='black',font=t)
    o.save(out,quality=88);print(out,o.size)
if __name__=='__main__':
    p=pickle.load(open(sys.argv[1],'rb'));keep=[f for f in p['fills'] if not(f[0]=='pearl' and 'nopearl' in sys.argv)]
    sheet(p['metal'],[*keep,*(('yellow',m) for n,m in p['findings'])],sys.argv[2],int(sys.argv[3]))
