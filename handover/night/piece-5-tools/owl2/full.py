import sys,time,pickle; S='/tmp/claude-0/s/018418017433/scratchpad/'; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import build as b; from pathlib import Path
v=sys.argv[1]; t=time.time(); p=b.build(Path(S+'photos/DP-12990-011.jpg'),light=v=='light')
m=p.metal; print(v,round(time.time()-t),'s',len(m.faces),round(m.volume*.0155,3),'g',m.extents.round(2),m.is_watertight,len(m.split(only_watertight=False)),[(n,round(q.volume*.0155,3),q.is_watertight,len(q.split(only_watertight=False))) for n,q in p.parts],flush=True)
pickle.dump(p,open(S+f'owl2/full_{v}.pkl','wb'))
