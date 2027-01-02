import sys,pickle,numpy as np; W=__import__('os').environ['SUN_W']+'/w/'; sys.path[:0]=['engine']
import export; from bench import stray_rods as S
b=pickle.load(open(W+f'r_{sys.argv[1]}.pkl','rb'))[0]; w,r=export.clean_for_stl(b,bore={'id_mm':17.35}); placed=r.get('placed',[]); print('bare',len(export.pinch_edges(b)),'placed',len(placed),{k:v for k,v in r.items() if k!='placed'},len(w.faces),flush=True)
if placed: print(S.judge(b,w,placed))
