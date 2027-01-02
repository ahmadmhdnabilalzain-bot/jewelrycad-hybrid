import sys,importlib,traceback; sys.path[:0]=['/home/user/jewelrycad-hybrid/engine']
bad=0
for n in sys.argv[1:]:
    m=importlib.import_module(n)
    for f in [x for x in dir(m) if x.startswith('test_')]:
        try: getattr(m,f)(); print('ok',n,f,flush=True)
        except Exception: bad+=1; print('FAIL',n,f); traceback.print_exc()
print('bad',bad)
