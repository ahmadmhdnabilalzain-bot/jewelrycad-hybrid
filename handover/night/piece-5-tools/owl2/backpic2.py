import sys,pickle,dataclasses,numpy as np; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import build as m,traced; from bench import look,camera; from PIL import Image
S='/tmp/claude-0/s/018418017433/scratchpad/'; p=pickle.load(open(S+'owl2/full_standard.pkl','rb')); q=dataclasses.replace(p,metal=p.as_set,as_set=None); c=dataclasses.replace(p,as_set=None,stones=[],findings=())
def pic(x,n,size): return Image.open(look._draw(x,('under',),S+'owl2/'+n,size)['under']).convert('RGBA')
def flat(i): W=Image.new('RGBA',i.size,(150,150,150,255)); W.alpha_composite(i); return W.convert('RGB')
k=sys.argv[1]
if k!='join': flat(pic(c if k=='cast' else q,'b'+k,1900)).save(S+f'owl2/back_{k}.png'); sys.exit()
a,b=(Image.open(S+f'owl2/back_{n}.png') for n in ('cast','set')); w,h=a.size; O=Image.new('RGB',(w+8,h//2)); O.paste(a.resize((w//2,h//2)),(0,0)); O.paste(b.resize((w//2,h//2)),(w//2+8,0)); O.save(R+'/agent/pieces/met238030/judge/close_back.jpg',quality=88)
x=(int(.60*w),int(.40*h),int(.92*w),int(.68*h)); A,B=a.crop(x),b.crop(x); O=Image.new('RGB',(A.width*2+8,A.height)); O.paste(A,(0,0)); O.paste(B,(A.width+8,0)); O.save(R+'/agent/pieces/met238030/judge/close_lip_behind.jpg',quality=90); print(O.size)
