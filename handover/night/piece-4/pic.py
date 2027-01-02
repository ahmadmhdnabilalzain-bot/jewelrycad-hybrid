"""pic.py std|light views...: the built piece from the pickle, drawn"""
import sys,pickle,time;import os;S=os.environ['SCRATCH'].rstrip('/')+'/';sys.path[:0]=['agent/pieces/rehearsal_r2','engine']
from pathlib import Path
import frame
from bench import look,checklist
from bench.piece import Piece
w=sys.argv[1];d=pickle.load(open(f'{S}w_{w}.pkl','rb'))
o=checklist.Order('pendant','18k','yellow',bodies=4,design='rehearsal_r2',length_mm=60)
p=Piece(metal=d['metal'],stones=[],order=o,camera=frame.camera(),photo_stones=[],findings=d['findings'],fills=d['fills'])
out=Path(S)/f'pic_{w}';out.mkdir(exist_ok=True);t=time.time()
look._draw(p,tuple(sys.argv[2:]),out,2400,'studio');print('drawn',round(time.time()-t),list(out.iterdir()))
