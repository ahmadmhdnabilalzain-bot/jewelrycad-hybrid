import sys,os; sys.path[:0]=['.',os.environ['S']]
import numpy as np, form, look
c=form.block(.1); c.f=np.load(f"{os.environ['S']}/cache/{sys.argv[1]}.npy"); form.build=lambda *a: c
sys.argv=['look.py',os.environ['PHOTOS'],os.environ['S']+'/out/look.jpg','.1']
exec(compile(open('look.py').read(),'look.py','exec'))
