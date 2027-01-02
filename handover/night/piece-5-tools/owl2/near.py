# the machine table's reading close round the eyes of a saved build, 8 times as dense; the thin places by their place in the eye
import sys,pickle; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import build as b,traced,castability as c,numpy as np; from bench import machines
if __name__=='__main__':
    for f in sys.argv[1:]:
        p=pickle.load(open(f,'rb')); M=b.seats.trimesh_to_manifold(p.metal)
        for k,px in enumerate(traced.EYES):
            e=b.Eye.on(px); K=M^b.m3.Manifold.cylinder(30,6.6,6.6,128).translate((float(e.at[0]),float(e.at[1]),-10)); B=sorted(K.decompose(),key=lambda x:-x.volume())[:1]
            a=np.linspace(0,2*np.pi,90)[:,None]; rings=np.vstack([e.at+r*(np.cos(a)*e.axes[0]+np.sin(a)*e.axes[1])+h*e.axes[2] for r in (4.1,4.8,5.4) for h in (-1,-.3,.4,1.1)])
            F=c.thickness_field(B,near=rings); g=c.sample_graph(F); cls=c.classify_regions(F,g,None)[0]; u=(F['P']-e.at)@np.array(e.axes).T; r=np.hypot(u[:,0],u[:,1])
            for q,C in (('wall',machines.WALL_CLASSES),('wire',machines.ROD_CLASSES)):
                ok=machines._through(F)&np.isin(cls,C)&(r<6.3)
                for name,z in (('shells',(r<5.1)&(u[:,2]>.35)),('below',~((r<5.1)&(u[:,2]>.35)))):
                    w=machines._thinnest(F,g,ok&z,F['T'])
                    if w: v=(np.array(w['at'])-e.at)@np.array(e.axes).T; print(f.split('_')[-1],'eye',k,q,name,round(w['mm'],3),np.round(w['at'],2).tolist(),'r',round(float(np.hypot(*v[:2])),2),'h',round(float(v[2]),2),flush=True)
