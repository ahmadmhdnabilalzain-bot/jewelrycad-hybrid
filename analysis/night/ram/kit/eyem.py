import sys,os; sys.path.insert(0,'checks/kit')
import stage,form,numpy as np
from clay import Clay
S=os.environ['S']; cap=np.load(stage.CACHE/'cap.npz'); st=[]
for n in sys.argv[1].split(','):
    d=form.block(.045); d.f=np.load(f'{S}/cache/{n}.npy',mmap_mode='r'); a=((np.array([-9.5,-18,-5.5])-d.lo)/.045).astype(int); b=((np.array([9.5,8,14])-d.lo)/.045).astype(int)
    if '-a' in sys.argv: a=a*0; b=np.array(d.f.shape)
    e=Clay(d.lo+a*.045,d.lo+a*.045+.045,.045); e.f=np.array(d.f[tuple(slice(i,j) for i,j in zip(a,b))]); e.shape=np.array(e.f.shape); m=e.mesh; e.mesh=lambda m=m: m(blur=0); st.append(e)
stage.sheet(st,eval(sys.argv[2]),sys.argv[3],cap,wide=int(sys.argv[4]),marks='-m' in sys.argv,ways=os.environ.get("WAYS","c"))
