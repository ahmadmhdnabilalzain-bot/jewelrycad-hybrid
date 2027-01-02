# runs a script with a memory cap and says what it used
import resource,sys,runpy
resource.setrlimit(resource.RLIMIT_DATA,(4_500_000_000,)*2); sys.argv=sys.argv[1:]
try: runpy.run_path(sys.argv[0],run_name='__main__')
finally: print('peak GB',round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e6,2))
