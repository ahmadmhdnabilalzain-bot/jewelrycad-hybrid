import sys,pickle; S='/tmp/claude-0/s/018418017433/scratchpad/'; R='/home/user/jewelrycad-hybrid'; sys.path[:0]=[R+'/engine',R+'/agent/pieces/met238030']
from bench import shown_loss
a,b=(pickle.load(open(S+f'owl2/full_{v}.pkl','rb')) for v in ('standard','light')); print('judged',shown_loss.judged(a)); print('shows',[l.report() for l in shown_loss.find(a,b)])
