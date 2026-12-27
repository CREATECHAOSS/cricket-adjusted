import sys; sys.path.insert(0,'scripts')
import numpy as np
from career_data import load
from careers import *
from careers_test import crps, DEV
fmt=sys.argv[1]; c=load(fmt)
for a in sys.argv[2:]:
    kw={k:float(v) for k,v in (x.split('=') for x in a.split(',') if x)}
    R=[]
    for cut in DEV[fmt]:
        m=Model(c,cut,**kw); o=simulate(m,2010-cut,400,5); w=o['who']; H=2010-cut
        row=[]
        for k in ('runs','w','m','h','f'):
            x=c.y[k][w,m.E:m.E+H].sum(1); lo,hi=np.quantile(o[k],[.1,.9],1)
            row+=[crps(o[k],x).mean(), o[k].mean(1).sum()/x.sum(), ((x>=lo)&(x<=hi)).mean()]
        R.append(row)
    R=np.array(R); print(fmt,a.ljust(28),'runs %.1f %.2f %.2f | w %.2f %.2f %.2f | m %.2f %.2f %.2f | h %.3f %.2f | f %.3f %.2f'%(*R.mean(0)[:11],*R.mean(0)[12:14]),flush=True)
