# across the locks (and across the bags' cleft): height of back over valley, width from valley to valley, read on the clay along a line of the side photo
import sys, numpy as np
from scipy import ndimage as nd
from scipy.signal import find_peaks
from core import Field
from places import C
from relief import hit
CUTS={'R locks':('R',[(1560,1650),(1530,1750),(1480,1850),(1450,1960),(1450,2060),(1470,2130)]),'L locks':('L',[(2290,1530),(2310,1660),(2350,1760),(2390,1880),(2410,1980),(2420,2080),(2400,2200),(2370,2300)]),'R cheek to bags':('R',[(1900,1880),(1985,2060),(2060,2130),(2150,2180)]),'L cheek to bag':('L',[(1900,1760),(1960,1950),(2000,2120)])}
for n in sys.argv[1:]:
    z=np.load(n); F=Field(z['f'],float(z['step']),z['lo']); print(n.split('/')[-1])
    for k,(v,c) in CUTS.items():
        c=np.array(c,float); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))]; t=np.arange(0,s[-1],1.); px=np.stack([np.interp(t,s,a) for a in c.T],1); p=hit(F,C[v],px)[0]; w=C[v].eye-p.mean(0); w/=np.linalg.norm(w); h=p@w; mm=C[v].px_mm
        h=np.interp(t,t[np.isfinite(h)],h[np.isfinite(h)]); base=nd.gaussian_filter1d(h,55); q=h-base; hi=find_peaks(q,prominence=.08)[0]; lo=find_peaks(-q,prominence=.08)[0]; dep=[max(h[a:b+1].max()-max(h[a],h[b]),0) if False else h[a:b+1].max()-(h[a]+h[b])/2 for a,b in zip(lo[:-1],lo[1:])]; g=np.degrees(np.arctan(np.abs(np.gradient(h,1/mm))))
        print('  %-16s backs %2d  height over valleys, mm: median %.2f  (%s)  valley to valley %.2f mm  steepest flank %.0f deg'%(k,len(hi),np.median(dep) if dep else np.nan,' '.join('%.2f'%d for d in dep),np.median(np.diff(lo))/mm if len(lo)>1 else np.nan,np.percentile(g,97)))
