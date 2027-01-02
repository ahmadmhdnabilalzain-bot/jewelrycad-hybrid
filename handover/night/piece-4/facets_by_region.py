import sys;sys.path[:0]=['engine','agent/pieces/rehearsal_r2'];import numpy as np,trimesh,detail_metrics as D,perch
l=perch.perch_line()._line
for w in("standard",):
    m=trimesh.load(f'data/proof/signed/rehearsal_r2/{w}/rehearsal_r2 JOINED - NOT FOR CASTING.stl')
    t,kappa,h,smooth,band,mid,_,_,wide=D._facet_pairs(m);s=smooth;t=np.degrees(t[s]);P=mid[s];off=~band[s]
    for n,x in(('h',h[s]),('wide',wide[s])):
        q=D._wide(x)&off;v,p=t[q],P[q];i=l['tree'].query(p)[1];r=np.linalg.norm(p-l['c'][i],axis=1)
        print(w,n,len(v),'p95',round(np.percentile(v,95),2),'over',(v>5).sum())
        R={'perch':r<1.72};R['feet, tail']=~R['perch']&(p[:,1]<-15);R['thighs, belly']=(p[:,1]>=-15)&(p[:,1]<-5);R['breast, back']=(p[:,1]>=-5)&(p[:,1]<2);R['neck']=(p[:,1]>=2)&(p[:,1]<8);R['top']=p[:,1]>=8
        for k,g in R.items():print('   ',k,g.sum(),'over',(v[g]>5).sum(),flush=True)
        if n=='wide':
            g=v>5;u,c=np.unique(np.round(p[g]).astype(int),axis=0,return_counts=True);print('   mm spots',[(u[j].tolist(),int(c[j])) for j in np.argsort(-c)[:12]])
