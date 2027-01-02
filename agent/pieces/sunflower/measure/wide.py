import sys,pickle; W=__import__('os').environ['SUN_W']+'/w/'; sys.path[:0]=['engine']
import numpy as np, detail_metrics as D, collections
for n in sys.argv[1:]:
    m=pickle.load(open(W+f'r_{n}.pkl','rb'))[0]; q,v=D.graded_pairs(m)['turn']; b=v>5
    print(n,'graded',len(v),'over 5:',b.sum(),'pct',np.percentile(v,[50,80,90,95]).round(1))
    c=collections.Counter(map(tuple,np.c_[np.abs(q[b][:,:2]),q[b][:,2:]].round(0).astype(int).tolist())); print([(*k,x) for k,x in c.most_common(28)],flush=True)
