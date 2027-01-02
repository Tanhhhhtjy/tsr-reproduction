#!/usr/bin/env python3
"""Offline replay. Only the Python standard library and NumPy are needed."""
from pathlib import Path
import hashlib
import json
import math
import os
import re
import sys

if not __debug__:
    raise SystemExit("Do not disable assertions")
for name,value in {'CUDA_VISIBLE_DEVICES':'', 'NVIDIA_VISIBLE_DEVICES':'void',
                   'OPENBLAS_NUM_THREADS':'1', 'MKL_NUM_THREADS':'1',
                   'OMP_NUM_THREADS':'1'}.items():
    os.environ[name]=value
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent

def verify_tree():
    paths={}
    for entry in (ROOT/'SHA256SUMS').read_text().splitlines():
        h,path=entry.split('  ',1)
        assert re.fullmatch('[a-f0-9]{64}',h)
        f=ROOT/path
        assert path not in paths and f.resolve().is_relative_to(ROOT)
        assert f.is_file() and not f.is_symlink() and 0<f.stat().st_size<5_000_000
        assert hashlib.sha256(f.read_bytes()).hexdigest()==h,path
        paths[path]=h
    actual={str(f.relative_to(ROOT)) for f in ROOT.rglob('*')
            if f.is_file() and f!=ROOT/'SHA256SUMS' and '__pycache__' not in f.parts}
    assert set(paths)==actual,(actual-set(paths),set(paths)-actual)
    return len(paths)

def load(f):
    return json.loads(f.read_bytes())

def training(supply):
    models,steps,sections = set(),0,0
    for sub in ('main','shared71','poolcap','a1nat','gemma-controls/v2',
                'gemma-controls/v3','gemma-controls/v4'):
        d=ROOT/sub
        s,pr,fr=map(lambda p:load(d/p),['SUMMARY.json','protocol.json','freeze.json'])
        assert pr['source_sha256']==fr['original']['protocol.json']
        assert s['original_sha256']==fr['original']['SUMMARY.json']
        assert s['id']==pr['id']==fr['id']
        assert s['resources']['all_returned'] and s['resources']['external_api']==0
        sections+=s['resources']['n']
        if sub.startswith('gemma'):
            continue
        t=load(d/'verification/training.json')
        assert len(t)==4
        for model,r in t.items():
            assert model not in models
            models.add(model)
            assert s['terminal'][model]=={k:v for k,v in r.items() if k!='schedule_notes'}
            expected=supply['arms'][sub][r['arm']-1]
            assert r['steps']==expected['steps']==len(r['schedule_notes'])
            assert r['pairs']==expected['pairs']
            plan=load(d/'inputs'/('schedule-%d.json'%r['arm']))[str(r['seed'])]
            slots=[json.loads(z) for z in (d/'inputs'/('slots-%d.jsonl'%r['arm'])).read_text().splitlines()]
            assert len(plan)==r['steps']
            assert math.isclose(r['schedule_notes'][0][4],math.log(2),abs_tol=1e-5)
            n=r['steps']
            warm=math.ceil(n*.1)
            for k,(block,note) in enumerate(zip(plan,r['schedule_notes'],strict=True)):
                idx,b,w,lr,loss,norm=note
                assert idx==k+1 and b==len(block)
                assert w==sum(sum(slots[j][-2:]) for j in block)
                assert loss>=0 and norm>=0 and math.isfinite(loss+norm)
                mult=k/warm if k<warm else .5*(1+math.cos(math.pi*(k-warm)/(n-warm)))
                assert abs(lr-mult*1.e-5)<1.e-15
                steps+=1
    assert len(models)==16 and steps==324
    return dict(accepted_traces=len(models),optimizer_steps=steps,original_leases=sections)

def main():
    n=verify_tree()
    sys.path.insert(0,str(ROOT/'src'))
    import control, objective, supply
    s=supply.rebuild()
    assert json.loads(json.dumps(s))==load(ROOT/'verification/supply.json')
    slots=lambda k:supply.read('shared71','slots-%d.jsonl'%k)
    rows=supply.read('shared71','changes.jsonl')
    assert len(rows)==71
    for a,b,v in zip(slots(1),slots(2),rows,strict=True):
        i,p,q,h,l,t=v
        assert a[:3]==[i,p,q] and b[:3]==[i,h,l]
        assert t==('same' if [p,q]==[h,l] else 'opposite' if [p,q]==[l,h] else
                   'same_chosen' if p==h else 'same_rejected' if q==l else
                   'disjoint' if len({p,q,h,l})==4 else 'one_switched')
    checks=dict(manifest_entries=n,training=training(s),controls=control.rebuild(),
                selection={k:[j['pairs'] for j in v] for k,v in s['arms'].items()})
    checks['panels']=objective.rebuild()
    checks['route']='UNRESOLVED'
    checks['open_judged']=0
    checks['status']='PASS'
    print(json.dumps(checks,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2))

if __name__=='__main__':
    main()
