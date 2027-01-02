import sys,os; sys.path[:0]=['.','checks/kit',os.environ['S']]
import numpy as np, stage
c=stage.build(sys.argv[2] if len(sys.argv)>2 else None); np.save(os.environ['S']+'/cache/'+sys.argv[1]+'.npy',c.f)
