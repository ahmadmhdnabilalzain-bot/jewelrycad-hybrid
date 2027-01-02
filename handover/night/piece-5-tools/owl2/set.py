import sys,pickle; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
from bench import setter,lean; p=pickle.load(open(sys.argv[1],'rb'))
r=setter.room(p.metal,p.stones,p.as_set); print('problems',setter.problems(p.metal,p.stones,p.as_set,r)); print(setter.tightest(r)); print('lean',lean.refusal(p.as_set,p.stones)); print(str(r)[:900])
from bench import claws
