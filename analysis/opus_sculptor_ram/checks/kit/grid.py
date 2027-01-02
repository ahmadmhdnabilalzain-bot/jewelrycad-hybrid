import sys; sys.path.insert(0,'.')
from PIL import Image, ImageDraw, ImageEnhance
import traces
from marks import _AT
import os; P=os.environ['PHOTOS']
W=[('F',400,680,680,1060),('F',800,680,1080,1060),('L',360,640,740,1020),('R',620,640,1000,1020),('Q',1080,1080,1420,1500),('Q',560,1000,900,1420)]
o=Image.new('RGB',(3*820,2*1120),'white')
for i,(v,a,b,c,d) in enumerate(W):
    x,y,k=_AT[v]; im=traces.photo(v,P).crop((int(x+a*k),int(y+b*k),int(x+c*k),int(y+d*k)))
    s=min(810/im.width,1110/im.height); im=im.resize((int(im.width*s),int(im.height*s)),3); g=ImageDraw.Draw(im); q=im.width/(c-a)
    for t in range((a//50+1)*50,c,50): g.line([((t-a)*q,0),((t-a)*q,im.height)],fill=(0,90,255),width=1); g.text(((t-a)*q+2,2),str(t),fill=(0,0,255))
    for t in range((b//50+1)*50,d,50): g.line([(0,(t-b)*q),(im.width,(t-b)*q)],fill=(0,90,255),width=1); g.text((2,(t-b)*q+1),str(t),fill=(0,0,255))
    o.paste(im,(i%3*820,i//3*1120))
o.save(P+'/big.png')
