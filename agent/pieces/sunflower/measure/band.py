import sys,pickle; W=__import__('os').environ['SUN_W']+'/w/'; sys.path[:0]=['engine']
import final_check as F
m=pickle.load(open(W+f'r_{sys.argv[1]}.pkl','rb'))[0]
for x in F.check_band(m,F.Expected('ring',1,inner_diameter_mm=17.35)): print(x.name,x.status,x.value,x.limit,str(x.reason)[:200])
