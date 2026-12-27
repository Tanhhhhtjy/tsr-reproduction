"""Construct positive bets from design categories only. Feasibility is certified with exact integers."""
import sys,os,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_local import *
from laws import system
from functools import lru_cache
import numpy as np,scipy,math
from scipy.optimize import minimize
from collections import Counter
B=10**9
@lru_cache(None)
def cap(z,d):
    v=int((2**(z*d/2450))*B)
    lim=B**2450 << (z*d)
    while v**2450>lim:v-=1
    while (v+1)**2450<=lim:v+=1
    return v
def integerize(x,laws,cs,df):
    # Fixed safety correction if floating optimization exited on the wrong side of a boundary.
    c=[max(1,int(v*B)) for v in x]
    def cost(coef,numer):return sum(int(y)*int(w)for y,w in zip(coef,numer))
    ratio=F(1)
    for (z,den,v),limit in zip(laws,cs):
        use=cost(v,c);available=den*limit
        if use>available:ratio=min(ratio,F(available,use))
    c=[int(num*ratio) for num in c]
    assert min(c)>0
    for (z,den,v),limit in zip(laws,cs):
        assert limit==cap(z,df) and cost(v,c)<=den*limit
    return c
from fractions import Fraction as F
def one(key,tier):
    coords,goal,laws=system(key,tier)
    ref=np.array(list(map(float,goal)))
    prob=np.array([q for z,s,q in laws],float)/np.array([s for z,s,q in laws],float)[:,None]
    assert np.allclose(prob.sum(axis=1),1) and prob.max(axis=0).min()>0
    vals=[];meta=[]
    for d in range(1,5):
        limit=[cap(z,d) for z,s,q in laws]
        upper=np.array(limit)/B
        if len(goal)==1:
            g=[min(limit)];info=[0,0]
        else:
            r=minimize(lambda x:float(-np.log(x).dot(ref)*10),np.ones(len(ref)),
             method='SLSQP',jac=lambda x:-10*ref/x,
             bounds=[(1e-5,None)]*len(ref),
             constraints=[dict(type='ineq',fun=lambda x:upper-prob@x,jac=lambda x:-prob)],
             options=dict(ftol=1e-10,maxiter=750,disp=False))
            assert np.all(np.isfinite(r.x)) and min(r.x)>0
            g=integerize(r.x,laws,limit,d);info=[int(r.status),int(r.nit)]
        vals.append(g);meta.append(info)
    return dict(coordinates=coords,n_laws=len(laws),weights=vals,solver=meta)
def main():
    # No opening row data or per-design frequencies in this job.
    pin=sha(R/'checks/design.json');design=rd('checks/design.json')
    status=Counter()
    for tier in ('A','B','B2'):
        results={}
        for key in design[tier[0]]:
            results[key]=one(key,tier)
            for s,steps in results[key]['solver']:status[s]+=1
        z=dict(mode=tier,scale=B,design=pin,solutions=results,scipy=scipy.__version__,numpy=np.__version__,
            script=sha(Path(__file__)),laws=sha(R/'src/laws.py'))
        print(tier,len(results),sum(r['n_laws'] for r in results.values()),dict(status),save('checks/weights-'+tier+'.json',z),flush=True)
if __name__=='__main__':main()
