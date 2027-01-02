import sys; sys.path[:0]=['engine','agent/pieces/scrollband']
import build as B,numpy as np,export; cam=B.camera_of(None)
rim=np.array(((105.2, 362.5), (105.2, 370.0), (105.8, 380.0), (107.9, 388.3), (112.5, 396.7), (117.9, 402.9),(121.7, 354.6), (125.8, 357.1), (129.2, 360.8), (132.9, 366.2), (135.4, 371.7)))
G=B.stones(B.stations()); w=[]
for s in G:
    a=np.linspace(0,2*np.pi,720); q=np.array(s.position)+1.1*(np.outer(np.cos(a),s.x_axis)+np.outer(np.sin(a),np.cross(s.direction,s.x_axis)))
    w.append(np.linalg.norm(np.asarray(cam.project(q)[0])[:,None]-rim,axis=2).min(0).max())
t=export.gem_mesh(G[0]).vertices; print(B.PEG_ABOVE,'rim worst px %.3f (<1.5)'%min(w),'tip inside %.4f (>.1)'%(np.hypot(t[:,0],t[:,2]).min()-B.ORDERED/2))
