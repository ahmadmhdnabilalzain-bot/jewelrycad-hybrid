import sys; from PIL import Image
W=1700; ims=[Image.open(__import__('os').environ['SUN_W']+f'/w/p2_{n}.png').convert('RGB') for n in sys.argv[1:]]; ims=[i.resize((W,int(i.height*W/i.width))) for i in ims]
s=Image.new('RGB',(W,sum(i.height+10 for i in ims)),'white'); y=0
for i in ims: s.paste(i,(0,y)); y+=i.height+10
s.save(__import__('os').environ['SUN_W']+'/w/sheet.png')
