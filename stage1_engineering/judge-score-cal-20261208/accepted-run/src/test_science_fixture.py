"""CPU-only synthetic endpoint test for the independent terminal scorer; no blind data or model."""
from paths import *
from unittest.mock import patch
from tempfile import TemporaryDirectory
import independent_science as audit

def run():
    with TemporaryDirectory(dir=RUN/'work') as t:
        d=Path(t);work=d/'run';train=d/'fixture-training';sup=d/'supplement';eng=d/'fake-engineering'
        legacy=eng/'judge-verify-then-score-20261206'
        families=['xor','sheets','majority','halfstock','checksum','join']
        styles=['dual_front','dual_back','short','natural_cot']
        closed=[];term={};other={}
        for i in range(192):
            for j in range(2):
                w=(i+j)%2
                keys=[f'f{i}-{j}-{k}' for k in (0,1)]
                closed.append(dict(source=f'fixture-{i}',variant=j,winner_slot=w,keys=keys,style=styles[i%4],family=families[i%6]))
                for k,key in enumerate(keys):
                    v=float(5 if k==w else 0);term[key]=[v,v,.98];other[key]=[5-v,5-v,.98]
        save(train/'data/held-mapping.json',closed);save(work/'panels/closed-directions.json',dict([('closed-terminal',term)]+[(s,other) for s in ('closed-base','closed-Cal-D','closed-raw-D')]))
        save(work/'panels/closed.json',dict(status='PASS',counts=[192,96,96,48],transitions=dict(raw_verify=[192,0]),p=2.**-192))
        rows=[];anchors=[];scores={};controls={}
        for i in range(276):
            k=f'pair-{i}';v=dict(id=k,keys=[k+'a',k+'b'],winner=i%2,near=i<69,short=i<107,group='anchor' if i>=272 else 'public')
            (rows if i<272 else anchors).append(v)
            for j,key in enumerate(v['keys']):
                u=float(5 if j==i%2 else 0);scores[key]=[u,u,.98]
            if i<272:controls[k]=[False,True]
        save(legacy/'truth.json',anchors)
        save(work/'panels/public-directions.json',{'public-terminal':scores})
        save(work/'panels/public.json',dict(status='PASS',paired={a:dict(one_sided_lower95=1.) for a in ('raw_D','Cal_D')}))
        save(sup/'control-rows.json',{a:{'public':{'1':{'per_pair':controls}}} for a in ('raw_D','Cal_D')})
        gs=[];pool={}
        for i in range(15):
            k=f'group-{i}';slots=[]
            for j in range(7):
                key=k+str(j);slots.append(dict(key=key,nonblank=True,strip_sha=key,chars=20 if i<10 else 3000));pool[key]=[float(j)/2,float(j)/2,.98]
            gs.append(dict(id=k,slots=slots))
        save(sup/'cohorts.json',dict(public_ids=[r['id'] for r in rows],pool_ids=[g['id'] for g in gs]))
        save(legacy/'public/truth.json',dict(public=rows,pool=gs));save(work/'panels/pool-directions.json',{'pool-terminal':pool})
        save(work/'panels/pool.json',dict(status='PASS',counts={'3':dict(legal=10,legal_wide=10,unfiltered_wide=15)}))
        with patch.multiple(audit,RUN=work,V=train,SUP=sup,ENG=eng):audit.independent_panels()
        result=read(work/'checks/independent-panel-gates.json')
        assert len(result['panels'])==3 and all(v['status']=='PASS' for v in result['panels'].values())
if __name__=='__main__':run()
