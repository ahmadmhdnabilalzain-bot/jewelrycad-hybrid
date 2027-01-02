import sys,pickle,time,resource,io; W=__import__('os').environ['SUN_W']+'/w/'; sys.path[:0]=['engine','agent/pieces/sunflower']
import build as B, seats, trimesh
n=sys.argv[1]; light='light' in sys.argv; t=time.time(); man,loose=B.one_body(B.castings(light)); m=seats.manifold_to_trimesh(man); print('loose',loose,len(m.faces),round(m.volume,1),'g',round(m.volume*.01555,3),round(time.time()-t),'s',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e6)
pickle.dump((m,[]),open(W+f'r_{n}.pkl','wb')); q=trimesh.load(io.BytesIO(m.export(file_type='stl')),file_type='stl'); print('as read watertight',q.is_watertight,len(q.faces))
