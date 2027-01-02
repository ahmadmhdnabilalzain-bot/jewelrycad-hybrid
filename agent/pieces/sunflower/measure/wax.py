# wax.py NAME: every wall the wax floor of 0.40 refuses, by drawn part, with how much of it is seen from outside
import re; W=__import__('os').environ['SUN_W']+'/w/'
s=open('agent/pieces/sunflower/measure/who.py').read(); i=s.index("gr=castability.sample_graph"); exec(s[:i].replace("F=pickle.load(open(W+f'F_{sys.argv[1]}.pkl','rb'))[1]","""
import os
if not os.path.exists(W+f'F_{sys.argv[1]}.pkl'):
    m=pickle.load(open(W+f'r_{sys.argv[1]}.pkl','rb'))[0]; F=castability.analyse(m.triangles,kind='ring',karat=18,scale=1.0)[1]; pickle.dump(({},F),open(W+f'F_{sys.argv[1]}.pkl','wb'))
F=pickle.load(open(W+f'F_{sys.argv[1]}.pkl','rb'))[1]"""))
gr=castability.sample_graph(F); T,c,A=F['T'],F['cls'],F['A']; th=M._through(F)
k=th&np.isin(c,M.WALL_CLASSES)&(T<.395); lab,ar=M._patch_area(gr,k,A); big=np.flatnonzero(ar>=.25); s_=np.flatnonzero(k&np.isin(lab,big))
print('wall class under .40:',round(float(A[k].sum()),1),'mm2; in patches of .25 mm2 or more',round(float(A[s_].sum()),1),'on',len(big),'places; whole surface',round(float(A.sum())))
p=np.abs(F['P'][s_]); p[:,2]=F['P'][s_,2]; d,i=t.query(p); w=np.where(d>.08,-1,own[i]); rows={}
for j in set(w):
    u=s_[w==j]; n=names[j] if j>=0 else 'filling'; rows[n]=(A[u].sum(),*np.percentile(T[u],[1,50]),u)
for n,(a,lo,md,u) in sorted(rows.items(),key=lambda x:-x[1][0])[:34]: print(f'{a:6.2f} mm2  T {lo:.2f} {md:.2f}  {n:34s}',np.median(np.c_[np.abs(F["P"][u][:,:2]),F["P"][u][:,2]],0).round(1),len(set(lab[u])))
pickle.dump((s_,w,names),open(W+f'wax_{sys.argv[1]}.pkl','wb'))
print({n:int((c==q).sum()) for q,n in enumerate(getattr(castability,'CLASSES',[]))} if hasattr(castability,'CLASSES') else '', M.WALL_CLASSES, M.ROD_CLASSES)
