# who.py <name> : which drawn part each thin patch belongs to
import sys,pickle,inspect,numpy as np,collections; W=__import__('os').environ['SUN_W']+'/w/'; sys.path[:0]=['engine','agent/pieces/sunflower']
import build as B, castability, seats; from bench import machines as M; from scipy.spatial import cKDTree
F=pickle.load(open(W+f'F_{sys.argv[1]}.pkl','rb'))[1]
# tag every solid with the line that made it
tags={}; base=B.skin
def line():
    f=sys._getframe(2); o=[]
    while f:
        if f.f_code.co_filename.endswith('sunflower/build.py') and f.f_code.co_name not in('skin','tube','plate','flat_wire','cord','rope','ball','bean','neck','beads','flat_ring','oval','<listcomp>','<genexpr>','flat'): o.append(f'{f.f_code.co_name}:{f.f_lineno}'); break
        f=f.f_back
    return o[0] if o else '?'
pts=[];own=[];names=[]
def note(m,kind):
    t=line()+' '+kind; v=np.asarray(seats.manifold_to_trimesh(m).vertices); 
    if t not in tags: tags[t]=len(tags); names.append(t)
    pts.append(v); own.append(np.full(len(v),tags[t])); return m
def wrap(n):
    g=getattr(B,n); setattr(B,n,lambda *a,**k:note(g(*a,**k),n))
for n in ('tube','plate','flat_wire','cord','ball','bean'): wrap(n)
g,P=B.Gallery(),B.strip_curve()
for f in (lambda:B.side_wall(g),lambda:B.shank(P),lambda:B.flower(False),lambda:B.shoulder_strip(P),lambda:B.leaf(False),lambda:B.rosette(),lambda:B.scrolls(),lambda:B.ties(g),lambda:B.bud(False)): f()
pts=np.vstack(pts);own=np.concatenate(own); q=np.abs(pts); q[:,2]=pts[:,2]; t=cKDTree(q)
gr=castability.sample_graph(F); T,c,A=F['T'],F['cls'],F['A']; th=M._through(F)
for name,cl,lim in (('wire',M.ROD_CLASSES,.29),('wall',M.WALL_CLASSES,.39)):
    k=th&np.isin(c,cl)&(T<lim); lab,ar=M._patch_area(gr,k,A); big=np.flatnonzero(ar>=.25); s=np.flatnonzero(k&np.isin(lab,big))
    p=np.abs(F['P'][s]); p[:,2]=F['P'][s,2]; d,i=t.query(p); w=own[i]; w=np.where(d>.06,-1,w)
    print(name,round(float(A[s].sum()),1))
    for j in sorted(set(w),key=lambda j:-A[s][w==j].sum())[:26]:
        u=s[w==j]; print('  ',round(float(A[u].sum()),2),'T',np.percentile(T[u],[1,50,99]).round(2),names[j] if j>=0 else 'filling/far','at',np.median(np.c_[np.abs(F['P'][u][:,:2]),F['P'][u][:,2]],0).round(1),'z',F['P'][u][:,2].min().round(1),F['P'][u][:,2].max().round(1))
