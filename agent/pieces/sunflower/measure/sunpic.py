import sys,pickle,dataclasses; sys.path[:0]=['engine','agent/pieces/sunflower']
import build as B; from bench import look; from PIL import Image
W=__import__('os').environ['SUN_W']+'/'; n=sys.argv[1]; m=pickle.load(open(W+f'w/r_{n}.pkl','rb'))[0].copy().apply_translation(B.SHIFT)
for spec in sys.argv[2:]:
    name,box=spec.split('='); x,y,w,h,k=map(float,box.split(',')); c=B.CAMERA
    c=dataclasses.replace(c,cx=(c.cx-x)*k,cy=(c.cy-y)*k,focal=c.focal*k,width=int(w*k),height=int(h*k))
    v=look.render(m,[],c,W+f'w/v_{name}','yellow',views=('photo',),samples=96)
    r=look.on_white(v['photo']).resize((int(w*k),int(h*k))); r.save(W+f'w/own_{name}.jpg',quality=92)
    b=Image.open(W+'photos/f1.jpg').convert('RGB').crop((int(x),int(y),int(x+w),int(y+h))).resize(r.size,3)
    s=Image.new('RGB',(b.width*2+8,b.height)); s.paste(b,(0,0)); s.paste(r,(b.width+8,0)); s.save(W+f'w/side_{name}.jpg',quality=92); print(name,s.size)
