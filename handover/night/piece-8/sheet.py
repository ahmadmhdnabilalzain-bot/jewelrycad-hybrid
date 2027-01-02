import sys; S='/tmp/piece8'; n=sys.argv[1]; sys.path[:0]=['engine','agent/pieces/'+n]
import build as B; from bench import look, finish; from bench.piece import shape_of; from PIL import Image, ImageDraw, ImageFont
p=B.build(f'{S}/photos/{n}.input.png'); print('shape',shape_of(p)); g=look.gems(p.stones)
def draw(m,gems,views,out):
    kw={}
    if p.plated: m,ex=finish.areas(m,p.plated); kw={'extras':ex}
    return look.render(m,gems,p.camera,out,'yellow',views=views,samples=96,**kw)
small=('front','top','side','back','under'); a=draw(p.metal,[] if n=='ring008' else g,('photo',),S+'/sh1') if n=='ring008' else {}
b=draw(p.as_set,g,('photo',)+small,S+'/sh2'); im=Image.new('RGB',(2000,1500),'white'); d=ImageDraw.Draw(im); f=ImageFont.load_default(28)
def put(path,x,y,w,t):
    i=Image.open(path).convert('RGBA').resize((w,w)); im.paste(i,(x,y+40),i); d.text((x+16,y+10),t,'black',f)
if a: put(a['photo'],0,0,1000,'as cast, no stones (as in the photo)'); put(b['photo'],1000,0,1000,'with its stones set')
else: put(b['photo'],0,0,1000,"the photo's view, stones set"); put(b['top'],1000,0,1000,'from above')
for k,v in enumerate(small): put(b[v],k*400,1060,400,v)
im.save(f'agent/pieces/{n}/sheet.jpg',quality=88)
