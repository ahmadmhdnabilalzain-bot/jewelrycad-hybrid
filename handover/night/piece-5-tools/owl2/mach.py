# the machine table alone, for the piece as it is or with another lip root: mach.py [root]
import sys,time,pickle; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
import build as b; from bench import machines; from pathlib import Path
if __name__=='__main__':
    machines.SAMPLING_GB_PER_MFACE=1e4; S='/tmp/claude-0/s/018418017433/scratchpad/'; t=time.time()
    if len(sys.argv)>1: b.LIP_ROOT=float(sys.argv[1]); b.LIP_TIP=min(b.LIP_TIP,b.LIP_ROOT)
    p=b.build(Path(S+'photos/DP-12990-011.jpg')); print('built',round(time.time()-t),'lip',b.LIP_ROOT,flush=True)
    if len(sys.argv)==1: pickle.dump(p,open(S+'owl2/full_standard.pkl','wb'))
    a=machines.table(p.metal,p.order); print(round(time.time()-t),{k:a['measures'][k] for k in('wall','wire','spot','gap','detail')})
    for n,v in a['printers'].items(): print(n,v['answer'],[w[:110] for w in v['why']])
    for n,v in a['casting_process'].items(): print('CAST',n,v['answer'],v['why'],[w[:120] for w in v['risks']])
    print('casters',{n:v['answer'] for n,v in a['casters'].items()}); print('no_route',machines.no_route(a))
