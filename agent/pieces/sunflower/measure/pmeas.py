import sys,numpy as np; sys.path[:0]=['engine','agent/pieces/sunflower']
import build as B, seats, castability, manifold3d as m3; from bench import machines as M, valleys, cuts
def rep(n,man):
    print(n,'bodies',len(man.decompose()),'shells',seats.manifold_to_trimesh(man).body_count,'faces',man.num_tri())
    f=valleys.fillings(seats.manifold_to_trimesh(man),B.VALLEY,thin=B.GAP); q=f.decompose(); add=[(round((x-man).volume(),4),(np.array(x.bounding_box()).reshape(2,3).mean(0)).round(2).tolist()) for x in q]; add=sorted([a for a in add if a[0]>2e-4],reverse=True); print('  closing 0.16 adds outside:',len(add),add[:5])
    t=seats.manifold_to_trimesh(man); c=sorted(cuts.find(t)[0],key=lambda x:x['mm']); print('  cuts <.13:',[(round(x['mm'],3),np.round(x['at'],2).tolist()) for x in c if x['mm']<.13][:8],'of',len(c))
    F=castability.analyse(t.triangles,kind='pendant',karat=18,scale=1.0)[1]; g=castability.sample_graph(F); th=M._through(F)
    for w,cl,l in (('wall',M.WALL_CLASSES,.395),('wire',M.ROD_CLASSES,.295)):
        k=th&np.isin(F['cls'],cl)&(F['T']<l); lab,ar=M._patch_area(g,k,F['A']); print('  ',w,'under',l,round(float(F['A'][k].sum()),2),'mm2; refused',sorted([(round(float(a),2),round(float(np.median(F['T'][lab==b])),2),F['P'][lab==b].mean(0).round(1).tolist()) for b,a in enumerate(ar) if a>=.25],reverse=True)[:6])
rep('petal',B.slurry(B.outer_petal(0.),across=.17)); 
d=np.radians(15); q=[p for p in B.flower() if np.hypot(*np.array(p.bounding_box()).reshape(2,3).mean(0)[:2])<.3]; print(len(q)); rep('head',max(q,key=lambda p:p.num_tri()))
