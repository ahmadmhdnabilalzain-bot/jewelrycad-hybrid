from PIL import Image
import os; P=os.environ['PHOTOS']+'/'
i=[Image.open(f'clay_{k}.jpg') for k in('front','left_profile','right_profile','three_quarter')]
i=[k.resize((1000,k.height*1000//k.width)) for k in i]
h=max(i[0].height,i[1].height)+10
o=Image.new('RGB',(2010,h+max(i[2].height,i[3].height)),'white')
for n,k in enumerate(i): o.paste(k,(n%2*1010,n//2*h))
o.save(P+'f.png')
