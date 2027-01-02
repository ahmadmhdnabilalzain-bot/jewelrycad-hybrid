import sys,importlib; sys.path[:0]=['/home/user/jewelrycad-hybrid/tools','/home/user/jewelrycad-hybrid/engine']
for f in sys.argv[1:]:
    m=importlib.import_module(f); bad=n=0
    for k in dir(m):
        if k.startswith('test_') and callable(getattr(m,k)):
            n+=1
            try: getattr(m,k)()
            except Exception as e: bad+=1; print('FAIL',k,str(e)[:300])
    print(f,'run',n,'bad',bad)
