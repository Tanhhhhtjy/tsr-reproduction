from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from fractions import Fraction
import cache3,assemble3,fit_plan
def main():
    prereq()
    h,p,g,m,w=cache3.pre()
    g0=read(HROOT/'static-steps.json')
    missing=set(sorted(h,key=lambda k:stable('miss',k))[:93])
    ok={k:dict(orders=[dict(ids=[0]*h[k]['pair_input'])])for k in set(h)-missing}
    mon=set(m['human']);a=set(sorted(ok)[:1152])
    r=assemble3.fill(h,ok,mon)
    assert set(r)==missing and not mon.intersection(r.values()) and all(bucket(h[k])==bucket(h[v])for k,v in r.items())
    for val in [0,1381,1382,1383,1535,1536]:
        live=set(sorted(h,key=lambda k:stable('miss',k))[:val])
        try: z=assemble3.fill(h,live,mon)
        except assemble3.SupplyError:assert val<1383
        else:assert len(z)==1536-val and val>=1383
    pool={}
    for k,v in p.items():pool[v['source']]=k
    near={stable('demo',k):dict(p[k],parent_view=k)for k in list(pool.values())}
    cases=[]
    for n in [15,16,41,72,73]:
        z=dict(list(near.items())[:n])
        try:b,controls,counts,sub,people=assemble3.assigned(h,p,g,z,dict.fromkeys(list(p)[::7]),ok,a)
        except AssertionError:
            if 16<=n<=72:raise
            continue
        assert n in (16,41,72)and controls==m and len(people)==1536
        assert all([g0[str(t['i'])][k]==t[k]for t in b for k in ('i','source','human') if k in g0[str(t['i'])]])
        assert all(sorted(x for lane in t['lane']for name,x in lane if name=='extract')==t['extract']for t in b)
        assert sum(len(t['program'])for t in b)==576+n
        for k,mass in [('extract',8),('program',2)]:
            assert sum((len(t[k])*Fraction(mass,100*288*len(t[k]))for t in b if t[k]),Fraction(0))==Fraction(mass,100)
        cases.append(dict(n=n,dynamic=len(z),human_slot_proof=counts,repairs=len(sub)))
    assert len(cases)==3
    x=dict(status='passed',monitor_sha=idh(m),n_cases=len(cases),tests=cases,scope='shape-only; no natural cache or model used')
    save(V3/'checks/scheduler.json',x);print('OK',len(cases))
if __name__=='__main__':main()
