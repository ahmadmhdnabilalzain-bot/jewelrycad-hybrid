import sys; S='/tmp/piece8'; n=sys.argv[1]; sys.path[:0]=['engine','agent/pieces/'+n]
import build as B; from bench import look, finish; from PIL import Image
p=B.build(f'{S}/photos/{n}.input.png')
if n=='ring008': m,kw=p.metal,{}; g=[]
else: m,ex=finish.areas(p.as_set,p.plated); kw={'extras':ex}; g=look.gems(p.stones)
v=look.render(m,g,p.camera,S+'/chg_'+n,'yellow',views=('photo','top'),samples=96,**kw)
o=Image.new('RGB',(1806,900),'white')
for i,k in enumerate(('photo','top')): x=Image.open(v[k]).convert('RGBA').resize((900,900)); o.paste(x,(i*906,0),x)
o.save(f'agent/pieces/{n}/change.jpg',quality=88)
