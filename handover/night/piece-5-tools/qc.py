import sys,pickle
sys.path.insert(0,sys.argv[4]+'/engine'); S=sys.argv[2]
from bench import quick_check as q
p=pickle.load(open(f'{S}/{sys.argv[1]}_{sys.argv[3]}.pkl','rb'))
r=q.quick_check(p)
print(sys.argv[1],sys.argv[3],r.seconds)
for l in r.refused: print(' REFUSED',l)
for l in r.thin: print(' thin',l)
