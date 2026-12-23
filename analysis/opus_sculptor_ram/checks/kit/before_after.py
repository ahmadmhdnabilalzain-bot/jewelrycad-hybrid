# photo | before | after, for the forms changed: python ba.py before_dir out
import sys; from PIL import Image, ImageDraw
import look
N={'F':'front','L':'left_profile','R':'right_profile'}
W=[('L',560,480,1160,1080),('R',220,460,820,1060),('F',120,420,620,920),('F',760,420,1260,920),('F',400,560,980,1140),('L',300,440,900,1040),('R',540,440,1140,1040),('F',400,680,680,960)]
S=500; o=Image.new('RGB',(6*S+80,((len(W)+1)//2)*(S+16)),'white')
for i,(v,a,b,c,d) in enumerate(W):
    k=1500/look.BOX[v][0]; new=Image.open(f'clay_{N[v]}.jpg'); old=Image.open(f'{sys.argv[1]}/clay_{N[v]}.jpg')
    for n,(im,x) in enumerate(((new,0),(old,1512),(new,1512))):
        q=im.crop((int(x+a*k),int(b*k),int(x+c*k),int(d*k))); s=S/max(q.size); o.paste(q.resize((int(q.width*s),int(q.height*s)),3),(i%2*(3*S+40)+n*(S+6),i//2*(S+16)))
o.save(sys.argv[2],quality=92)
