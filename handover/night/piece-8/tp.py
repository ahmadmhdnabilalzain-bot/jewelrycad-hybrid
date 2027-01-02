import sys; sys.path.insert(0,'agent/pieces/scrollband'); import test_parts as T
bad=0; only=sys.argv[1:]
for n,f in list(vars(T).items()):
    if n.startswith('test_') and (not only or n in only):
        try: f(); print('ok',n,flush=True)
        except AssertionError as e: bad=1; print('FAIL',n,str(e)[:500],flush=True)
sys.exit(bad)
