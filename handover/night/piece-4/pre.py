"""pre.py std|light: everything that refused the parrot on 1 Jan 21:24, before it is signed again"""
import sys,time,pickle;from pathlib import Path
import os;S=os.environ['SCRATCH'].rstrip('/')+'/';R='agent/pieces/rehearsal_r2';sys.path[:0]=[R,'engine',S]
import numpy as np,trimesh,castability,final_check as fc,traceback
from bench import live,break_through,finish,checklist
w=sys.argv[1];t=time.time();ph=Path('data/night/r2/photo_cut.png');b=live._load(Path(R).resolve()/'build.py');p=b.build(ph,light=w=='light');print('built',round(time.time()-t),flush=True)
for n,m in p.castings:m.export(f'{S}w_{w}_{n}.stl')
pickle.dump({'metal':p.metal,'fills':p.fills,'findings':p.findings},open(f'{S}w_{w}.pkl','wb'))
print('fills',finish.fill_problems(p.metal,p.fills,p.findings),flush=True)
print('holes',break_through.check(p,ph),flush=True)
import test_bought_parts as tb
for n,f in list(vars(tb).items()):
    if n.startswith('test_'):
        try:f(p);print('ok',n,flush=True)
        except Exception as e:print('FAILED',n,str(e)[:600],flush=True)
for n,m in p.castings:
    c=castability.analyse(m.triangles,kind='pendant',karat=18,scale=1.0)[0]['checks'];print(n,round(m.volume*.0155,3),'g bodies',m.body_count,{k:(v['verdict'],v.get('reasons')) for k,v in c.items() if v['verdict']!='pass'},flush=True)
q=checklist._quality(p.metal,None,[],'pendant',18,None,len(p.castings));print('gate',q.get('verdict') if isinstance(q,dict) else q, {k:v for k,v in q.items() if k in('gauges','failed','fails','reasons','checks')} if isinstance(q,dict) else '',flush=True)
try:
    x=checklist.expected(p.order,None);r=fc.check_hollow_walls(p.metal,fc._surface(p.metal),x,[]);print('hollow',r.status,r.where,r.reason,flush=True)
except Exception:traceback.print_exc()
print('END',round(time.time()-t))
