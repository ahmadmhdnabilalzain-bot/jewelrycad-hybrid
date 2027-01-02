import sys; S='/tmp/piece8'; sys.path[:0]=['engine','agent/pieces/scrollband']
import build as B,numpy as np; from bench import look,finish
ph=S+'/photos/scrollband.input.png'; cam=B.camera_of(ph); s='set' in sys.argv; m,g=B.castings('light' in sys.argv,s); print(len(m.faces),round(m.volume*.0155,3)); m.export(S+'/lk.ply')
m2,ex=finish.areas(m,B.plating()); im=look.render(m2,look.gems(g) if s else [],cam,S+'/lk','yellow',views=('photo',),samples=128,extras=ex,**({'size':1800} if 'size' in look.render.__code__.co_varnames else {})); print(im)
