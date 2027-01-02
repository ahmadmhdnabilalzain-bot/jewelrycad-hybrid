import os,sys,numpy as np,form
S=os.environ['S']; c=form.block(.1); c.f=np.load(f'{S}/cache/{sys.argv[1]}.npy')
T={'R':([(824,787),(829,797),(828,808),(820,820)],[(460,778),(467,790),(472,800),(471,808),(465,813)]),'L':([(520,806),(512,820),(513,836)],[(936,782),(928,800),(925,810),(922,818)])}
for v,(a,b) in T.items():
    a=np.array(a,float); b=np.array(b,float); m=form.BALL[v]; mid=np.array(m,float).mean(0); q=a+(mid-a)/np.linalg.norm(mid-a,axis=1)[:,None]*5
    n=form.at(c,v,q)[0]; k=1 if v=='L' else -1
    for p,s in zip(n,a):
        w=p+np.array([1.,0,0])*np.linspace(-2,2,401)[:,None]; u=form.CAM['F'].project(w)[0]-(320,150); g=u[:,0]-np.interp(u[:,1],b[:,1],b[:,0]); i=abs(g).argmin(); print(v,s.tolist(),'ours',p.round(2).tolist(),'must come out by mm',round(float(k*(w[i,0]-p[0])),2))
