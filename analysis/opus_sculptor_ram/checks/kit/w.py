import sys;sys.path.insert(0,'.')
import traces; traces.SHADOW={k:[] for k in 'FLRQ'}
sys.argv=['checks/judge_lines.py',sys.argv[1]]
exec(compile(open('checks/judge_lines.py').read(),'checks/judge_lines.py','exec'),{'__name__':'__main__','__file__':'checks/judge_lines.py'})
