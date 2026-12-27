"""Bind sealed numerical tables, global steps and local subgroups. No model or text."""
from pathlib import Path
from collections import Counter
import json, sys, os, hashlib
assert __debug__ and sys.flags.isolated and not os.environ.get("CUDA_VISIBLE_DEVICES")
R = Path(__file__).resolve().parents[1]
P = R.parents[1]
A = P/'analysis'/R.name
C = R/'checks'
archives = {"exposure":"d51f548da309e17b09ff702e775c5ba1598042e3c16e5861b1242a4686ef93f9",
            "length":"ab30774e70a7233a8734f41d365222c513d1c74bba0456dc646a49feb43a8a0e",
            "claim":"482b66a2cc66737f581ef805dbf5ef7449405bb2ef37a2abffc3fb4c8c0889b6"}
pins={}
def sha(b):return hashlib.sha256(b).hexdigest()
def read(f,expected=None):
    b=f.read_bytes()
    h=sha(b)
    key=str(f.relative_to(P))
    if expected:assert h==expected,key
    assert pins.setdefault(key,h)==h
    return b
def put(f,v):
    b=(json.dumps(v,sort_keys=True,ensure_ascii=False,indent=1,allow_nan=False)+'\n').encode()
    path=C/(f+'.json')
    if not path.exists():
        with path.open('xb')as out:out.write(b)
    assert path.read_bytes()==b,f
    return sha(b)
def get(key):
    return json.loads(read(C/(key+'.json')))
def src(*files):
    return {s:sha((R/'src'/s).read_bytes())for s in ['bind.py',*files]}
def old(name,stem):
    loc = R.parent/('dream-'+name+('-20261216' if name=='length' else '-20261221'))
    m=read(loc/'SHA256SUMS',archives[name]).decode()
    d={k.removeprefix('./'):h for h,k in (line.split(maxsplit=1)for line in m.splitlines())}
    p="checks/"+stem+".json"
    return json.loads(read(loc/p,d[p]))
def create():
    read(A/'DECISION.md','7cc1706fcc7bb1ebf7ac18bf1668e9d9719529e9db52055ee518cc52f1dca9ea')
    p=old('exposure','prior-order'); p['Mf1']=old('exposure','schedule')
    logs=old('exposure','earlier-rows')
    assert old('exposure','independent-order')['passed'] and old('exposure','independent-prior')['passed']
    direct=old('exposure','prestep-rows')
    past=old('claim','past-rows')
    sizes=old('length','pairs')
    assert len(past)==5000 and len(sizes)==3965
    base=old('exposure','earlier')['pins']
    out={};checks={}
    for arm,total in (("Mf0",131),("M1",144),("Mf1",123)):
        state=next(k for k in base if k.endswith(f'{arm}/checkpoint-{total}/trainer_state.json'))
        raw=json.loads(read(P/state,base[state]))['log_history']
        assert len(raw)==len(logs[arm])==total
        seq=p[arm]
        assert all(x['position']==j for j,x in enumerate(seq))
        assert all(x['step']is None for x in seq[32*total:])
        out[arm]=[]; kinds=Counter()
        for t,(z,q)in enumerate(zip(logs[arm],raw,strict=True),1):
            assert t==z['step']==q['step']
            for k,m in [('loss','loss'),('h','rewards/chosen'),('r','rewards/rejected'),('margin','rewards/margins')]:
                assert z[k]==q[m]
            assert z['k']==4*q['rewards/accuracies']and 0<=z['k']<=4
            assert z['loss']>=0
            items=[]
            for j,s in enumerate(seq[32*(t-1):32*t]):
                i=s['i'];rank=s['rank']
                assert rank==j%8 and t==s['step']
                if arm=="Mf1":
                    row=past[i];dl=row['D1'];size=sizes[s['j']]
                    assert row['i']==size['i']==i and row['j']==s['j']==size['j']
                    assert all(size[k]==dl[k]for k in ('s','hi','lo','h','r','d'))
                    a,b=dl['hi'],dl['lo'];h,r=dl['h'],dl['r'];ht,rt=s['H_tokens'],s['R_tokens']
                    x=int(dl['s']=='M0');kind=row['class_id']
                    assert x==int(kind in ('added','replace_R'))
                else:
                    a,b=s['score'],s['low'];h,r=s['letters'];_,ht,rt=s['lengths']
                    x=int(s['source']=='Mf');kind='future' if x else 'same'
                kinds[kind]+=1
                assert 5>=a>b>=0 and min(h,r)>=0 and min(ht,rt)>0
                items.append(dict(i=i,rank=rank,x=x,kind=kind,hi=a,lo=b,letters=h-r,ht=ht,rt=rt))
            assert len(items)==len({s['i']for s in items})==32
            if arm=='Mf1':
                v=direct[t-1]
                assert all(z[k]==v[k]for k in z)
                for key,rows in [('all_ranks',items),('local',items[::8])]:
                    assert sum(r['x']for r in rows)==v[key]['M0']
                assert all(sum(r[k]for r in items[::8])==v[u]for k,u in [('ht','H_tokens'),('rt','R_tokens')])
            out[arm].append(dict(**z,records=items))
        x=sum(r['x']for u in out[arm]for r in u['records'])
        checks[arm]=dict(scheduled=32*total,unused=len(seq)-32*total,cross=x,same=32*total-x,by_source=kinds)
    print('used',checks)
    tables=put('blocks',out)
    print('rows',tables)
    print('binding',put('binding',dict(arms=checks,pins=pins,code=src(),rows=tables)))
if __name__=='__main__':create()
