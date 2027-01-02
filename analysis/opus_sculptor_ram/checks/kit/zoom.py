# photo | clay enlarged: python zoom.py out "[('L',x0,y0,x1,y1),..]" in crop px
import sys; from PIL import Image
import look
N={'F':'front','L':'left_profile','R':'right_profile','Q':'three_quarter'}
W=eval(sys.argv[2]); S=460; o=Image.new('RGB',(4*S+30,((len(W)+1)//2)*(S+10)),'white')
for i,(v,a,b,c,d) in enumerate(W):
    im=Image.open(f'clay_{N[v]}.jpg'); k=1500/look.BOX[v][0]
    for n,x in enumerate((0,1512)):
        q=im.crop((int(x+a*k),int(b*k),int(x+c*k),int(d*k))); s=S/max(q.size); o.paste(q.resize((int(q.width*s),int(q.height*s)),3),(i%2*(2*S+15)+n*(S+3),i//2*(S+10)))
o.save(sys.argv[1])
