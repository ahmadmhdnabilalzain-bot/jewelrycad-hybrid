import sys,pickle; W=__import__('os').environ['SUN_W']+'/w/'; sys.path[:0]=['engine']
from bench import cuts
m=pickle.load(open(W+f'r_{sys.argv[1]}.pkl','rb'))[0]
short=[]; f,u=cuts.find(m,short=short)
for n,l in (('found',f),('unmeasured',u),('short',short)):
    l=sorted([c for c in l if c['mm']<.20],key=lambda c:c['mm']); print(n,len(l)); [print('  ',c) for c in l[:16]]
