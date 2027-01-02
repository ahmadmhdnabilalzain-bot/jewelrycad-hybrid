import sys,re,hashlib; sys.path[:0]=['tools','engine']; n=sys.argv[1]
p='tools/kept_photos.tsv'; L=open(p).read().split('\n'); new=[l for l in L if not l.startswith(n+'\t')]; assert len(L)-len(new)==1; open(p,'w').write('\n'.join(new))
import test_image_sources as T
h=hashlib.sha256('\n'.join(sorted(T.read_list(T.ROOT/T.KEPT_LIST))).encode()).hexdigest()
q='tools/test_image_sources.py'; t=open(q).read(); assert T.KEPT_CLOSED in t; open(q,'w').write(t.replace(T.KEPT_CLOSED,h)); print(h)
