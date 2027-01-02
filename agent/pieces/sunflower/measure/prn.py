import sys,pickle; W=__import__('os').environ['SUN_W']+'/w/'; sys.path[:0]=['engine','agent/pieces/sunflower']
import build as B
from bench import machines, checklist
m=pickle.load(open(W+f'r_{sys.argv[1]}.pkl','rb'))[0]
t=machines.table(m,checklist.Order('ring','18k','yellow',inner_diameter_mm=B.BORE,design='sunflower')); M=t['measures']
print({k:M[k] for k in ('wall','wire','gap','detail','spot','cut') if k in M})
print("usable",len(machines.usable_printers(t)),machines.usable_printers(t)); print({p:(x["answer"],x["why"]) for p,x in t["casting_process"].items()}); print({k:(v["answer"],v["why"][:2]) for k,v in t["casters"].items()})
for k,v in t['printers'].items(): print(k,v['answer'],v['why'][:4])
