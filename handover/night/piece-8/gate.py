import sys,time; S='/tmp/piece8'; sys.path[:0]=['engine','agent/pieces/scrollband']
import build as B, export, numpy as np, seats
from cad import quality; from bench import razor_fins, shown_loss, checklist, machines; from bench.piece import Piece
ph=S+'/photos/scrollband.input.png'; B.own_photo(ph,B.MARK); o=checklist.Order('ring','18k','yellow',inner_diameter_mm=B.ORDERED,design='scrollband'); P=[]
for l in (False,True):
    m,g=B.castings(l); m.export(S+f'/sb{int(l)}.ply'); P.append(Piece(m,g,o,B.camera_of(ph),[]))
    e=export.pinch_edges(m); d=quality.detail_check(m,stones=g)
    print('LIGHT' if l else 'STD',round(m.volume*.0155,3),'g tight',m.is_watertight,'faces',len(m.faces),'bare',round(float(np.linalg.norm(np.diff(e,axis=1),axis=2).sum()),3) if len(e) else 0,'fins',len(razor_fins.fins(m)),'detail',d['pass'],d['failing'],flush=True)
    t=machines.table(m,o); print({k:str(v)[:160] for k,v in t.items()}); pr=t['printers']; print([(x,str(y)[:140]) for x,y in pr.items()] if isinstance(pr,dict) else [str({k:v for k,v in x.items() if k in ('id','name','machine','verdict','ok','fits','reasons','why','refused')})[:260] for x in pr],flush=True)
print('seen',shown_loss.words(shown_loss.find(*P)))
