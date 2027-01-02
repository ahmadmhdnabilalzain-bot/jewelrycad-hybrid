import sys; sys.path.insert(0,'.')
import numpy as np, look, cams, form
from scipy import ndimage as nd
C=cams.load(); mesh=form.build(.12).mesh(); k={**look.MM,'Q':look.MM['Q']/1.107}
for v in 'FQ':
    d,a,b,m,on=look.miss(mesh,C[v],v,sys.argv[1])
    for n,q in (('photo',m),('clay',on)):
        l,c=nd.label(~q); 
        for i,s in enumerate(nd.find_objects(l),1):
            A=(l[s]==i).sum()/k[v]**2
            if .03<A<30: print(v,n,'opening x',s[1].start,s[1].stop,'y',s[0].start,s[0].stop,'mm2',round(A,2))

