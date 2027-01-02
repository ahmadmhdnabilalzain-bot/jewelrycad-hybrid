import sys,pickle,time,importlib.util,dataclasses
from pathlib import Path
R=Path('/home/user/jewelrycad-hybrid'); S=Path('/tmp/claude-0/s/018418017433/scratchpad'); n,photo,w=sys.argv[1:4]
sys.path.insert(0,str(R/'engine')); d=R/'agent/pieces'/n; sys.path.insert(0,str(d))
spec=importlib.util.spec_from_file_location('piece_build',d/'build.py'); m=importlib.util.module_from_spec(spec); sys.modules['piece_build']=m; spec.loader.exec_module(m)
t=time.time(); kw={'light':True} if w=='light' else {}
p=m.build(None if photo=='-' else Path(photo),**kw)
print(n,w,'%.0fs'%(time.time()-t),len(p.metal.faces),'g18k %.2f'%(p.metal.volume*.0155),p.metal.extents.round(2),len(p.stones),flush=True)
pickle.dump(dataclasses.replace(p,assembly=None),open(S/f'base/{n}_{w}.pkl','wb')); p.metal.export(S/f'base/{n}_{w}.stl')
