# is the box of an eye to be seen in the skin? change of the field along the box's rim, near the skin, against an earlier form, edge.py OLD NEW (must be 0 but where the sheet moves skin)
import os,sys; sys.path[:0]=['.','checks/kit']
import numpy as np,form,stage
S=os.environ['S']; a,b=[np.load(f'{S}/cache/{n}.npy') for n in sys.argv[1:3]]; c=form.block(.1)
near=(np.abs(a)<.15)&(np.abs(a)>0); d=np.where(near,b-a,0)
k=c.f.copy(); c.f=stage.build('face').f; sh=form.turn(c); m=np.maximum(*[np.abs(q) for q in sh.values()])
still=(m<1e-3)[None]; px=np.abs(c.lo[0]+.1*np.arange(a.shape[0]))
d*=still; i=np.unravel_index(np.abs(d).argmax(),d.shape); print('where the sheet is still: most',np.abs(d).max().round(3),'at',(c.lo+.1*np.array(i)).round(1),'points over .02:',int((np.abs(d)>.02).sum()))
