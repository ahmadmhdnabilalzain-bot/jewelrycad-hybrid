"""The agent's road, as engine/jeweller/workshop.py `_ask` walks it, one call per question as written. Read only on the repo."""
import json,re,sys
from pathlib import Path
ROOT,SP=Path(sys.argv[1]),Path(sys.argv[2])
sys.path.insert(0,str(ROOT/'engine'))
from bench import brief,know
from bench.reading import Element,Reading
from jeweller import misses
import functools
know.decisions=functools.lru_cache(maxsize=1)(know.decisions)
know.maps=know.maps
A=json.load(open(SP/'assign.json'))
def names_of(q):
    piece,parts=A['K'][q['kind']]
    n=brief.maps_of(Reading(piece,'worn','18k yellow','not given',tuple(Element(a,'',1,t,'main',s) for a,t,s in parts)))
    if q['castg'] and 'casting_finishing' not in n: n=n+['casting_finishing']
    return n
def key(f):
    if f.where.startswith(know.DECISIONS):
        return next(k for k,(_,r) in know.decisions().items() if r['question']==f.title)
def pack(f): return {'key':key(f),'where':f.where,'title':f.title,'seen':f.show().split('\n')[1].strip()}
pages={};res=[]
for q in A['Q']:
    names=names_of(q); t=' '.join(names)
    if t not in pages: pages[t]=know.reading_page(names) if names else ''
    found=know.ask(q['question']); have=know.answers(q['question'],found); how=misses.strength(have)
    guess=[]
    if not have or how!='strong':
        ns=sorted(set(know.maps_asked(q['question']))|set(names))
        guess=know.nearest(q['question'],ns) if ns else []
    onpage=set(re.findall(r'^\[([a-z0-9_]+)\]',pages[t],re.M))
    ns=sorted(set(names)|set(know.maps_asked(q['question'])))
    near=[k for k in know.nearest(q['question'],names,12) if k in onpage] if names else []
    print(q['id'],flush=True) if int(q['id'][1:])%25==0 else None
    res.append({**q,'maps':t,'how':how,'have':[pack(f) for f in have],'related':[] if have else [pack(f) for f in found],'guess':guess,'pagenear':near})
json.dump(res,open(SP/'results.json','w'),ensure_ascii=False)
json.dump(pages,open(SP/'pages.json','w'),ensure_ascii=False)
import collections
print('pages',len(pages),'how',collections.Counter(r['how'] for r in res))
dec=know.decisions()
with open(SP/'allrows.txt','w') as f:
    for k,(p,r) in dec.items(): f.write(f"[{k}] ({p.stem}) {r['question']} -> {' '.join(str(r['answer']).split())} [{r['grade']}]\n")
