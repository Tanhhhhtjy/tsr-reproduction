"""Decompose actual D1 membership vs the same sampled current rows alone. CPU only."""
from pathlib import Path
from collections import Counter
import os,sys,json,math,statistics,hashlib
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
B=E/'judge-stage1-20261119/rebuild'; F=B/'src/frozen/src'
A=P/'analysis'/R.name
L=E/'dream-length-20261216'
assert not os.environ.get('CUDA_VISIBLE_DEVICES') and sys.flags.isolated and __debug__
pin={}
def sha(b):return hashlib.sha256(b).hexdigest()
def hh(s):return sha(s.encode())
def get(p,want=None):
    b=p.read_bytes();f=sha(b)
    if want:assert f==want,p
    pin[str(p.relative_to(P))]=f
    return b
def dump(name,v):
    p=R/'checks'/name
    b=(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if not p.exists():
        with p.open('xb') as g:g.write(b)
    assert p.read_bytes()==b
get(F/'length_pairing.py','9af69ded1f0a230f620250e4276acfa9370ac8ea9d04e2c4048e084202d2e3d8')
get(F/'score_validation.py','914eaa458b88a09b22b3f074a5eb55b5fc37c04eb6bcfc06643e5ddd2f44fdb9')
sys.path.insert(0,str(F))
from length_pairing import select_first_distinct_pair
from score_validation import remove_invalid_candidates
def incoming():
    get(A/'PAST_PLAN.md');get(Path(__file__))
    m=json.loads(get(B/'run-files-sha256.json','ed9897d87870665353022009ee84e545c7b39a437a09f8c8ef934d04ac5448aa'))
    def frozen(name):
        path='data/iter1/'+name+'.json'
        return get(B/'run'/path,m[path])
    d={s.removeprefix('./'):v for v,s in (row.split(maxsplit=1) for row in get(L/'SHA256SUMS','ab30774e70a7233a8734f41d365222c513d1c74bba0456dc646a49feb43a8a0e').decode().splitlines())}
    prior={q['i']:q for q in json.loads(get(L/'checks/pairs.json',d['checks/pairs.json']))}
    records=frozen('D1/train').splitlines()
    a,b=[json.loads(frozen('1_'+r+'_judgement')) for r in ['chosen','rejected']]
    assert len(a)==len(b)==5000 and len(records)==len(prior)==3965
    return a,b,prior,records
def select(x,y):
    r=select_first_distinct_pair(x,y,max_chosen_characters=2500)
    if not r['valid']:return dict(reason=r['reason'])
    a=r['chosen']['text'];b=r['rejected']['text']
    return dict(H=hh(a),R=hh(b),h=len(a),r=len(b),d=len(a)-len(b),hi=r['chosen_score'],lo=r['rejected_score'],s=r['rejected']['source'])
def valid(x):return 'reason' not in x
def run():
    a,b,p,records=incoming()
    z=[];empty=dict(responses=[],scores=[])
    qcounts=Counter(hh(v['prompt']) for v in a)
    sample={r['q']:r for r in json.loads(get(R/'checks/opportunity-rows.json')) if r['r'] is not None}
    assert len(sample)==139
    for i,(u,v) in enumerate(zip(a,b,strict=True)):
        assert u['prompt']==v['prompt'] and len(u['responses'])==len(v['responses'])==7
        x,y=map(remove_invalid_candidates,(u,v));q=hh(u['prompt'])
        solo=select(x,empty);both=select(x,y)
        if valid(both):
            t=p[i];original=json.loads(records[t['j']])
            assert q==hh(original['prompt']) and both['H']==hh(original['chosen'][-1]['content']) and both['R']==hh(original['rejected'][-1]['content'])
            assert all(t[g]==both[g] for g in ('s','h','r','d','hi','lo'))
            tag='added' if not valid(solo) else 'same' if both==solo else 'replace_R' if both['H']==solo['H'] else 'replace_H_or_both'
        else:
            assert i not in p;tag='lost' if valid(solo) else 'neither'
        detail=None
        if i in p and p[i]['old']:
            old=sample[q]
            assert old['source']==both['s']
            detail={k:old[k] for k in ('h','r','old_direct','up')}
        low=min(x['scores']) if x['scores'] else None
        pastlow=min(y['scores']) if y['scores'] else None
        z.append(dict(i=i,j=p[i]['j'] if i in p else None,q=q,single=qcounts[q]==1,class_id=tag,M1=solo,D1=both,meta=detail,
            current_min=low,past_min=pastlow,current_tie=len(set(x['scores']))==1,current_all_5=set(x['scores'])=={5},current_slots=len(x['scores']),past_slots=len(y['scores'])))
    assert sum(r['meta']!=None for r in z)==139
    return z
def stats(x):
    if not x:return dict(n=0)
    return dict(n=len(x),sum_d=sum(v['d'] for v in x),mean_d=statistics.mean(v['d'] for v in x),mean_h=statistics.mean(v['h'] for v in x),mean_r=statistics.mean(v['r'] for v in x),
       lo=Counter(str(v['lo']) for v in x),gap=Counter(str(v['hi']-v['lo']) for v in x),s=Counter(v['s'] for v in x),
       longer=sum(v['d']>0 for v in x),long=sum(v['d']>100 for v in x),near=sum(abs(v['d'])<=100 for v in x),
       over_r=sum(v['r']>2500 for v in x),over_h=sum(v['h']>2500 for v in x))
def group(g):
    x=[z for z in g if valid(z['M1'])]
    y=[z for z in g if valid(z['D1'])]
    c=[z for z in x if valid(z['D1'])]
    cat=Counter(z['class_id'] for z in g)
    s={k:stats([z[k] for z in (x if k=='M1' else y)]) for k in ('M1','D1')}
    table={}
    for name in ['same','replace_R','replace_H_or_both','added','lost','neither','common']:
        sub=c if name=='common' else [z for z in g if z['class_id']==name]
        both=[o for o in sub if valid(o['M1']) and valid(o['D1'])]
        diff=[z['D1']['d']-z['M1']['d'] for z in both]
        table[name]=dict(n=len(sub),same_score_rows=sum(z['current_tie'] for z in sub),all5=sum(z['current_all_5'] for z in sub),
           valid_7=sum(z['current_slots']==7 for z in sub),
           old=Counter(z['meta']['h']+z['meta']['r']+'_'+z['meta']['old_direct'] for z in sub if z['meta']),
           reasons_M1=Counter(z['M1'].get('reason','accepted') for z in sub),
           reasons_D1=Counter(z['D1'].get('reason','accepted') for z in sub),
           delta_sum=sum(diff),delta_mean=statistics.mean(diff) if both else None,longer_after=sum(k>0 for k in diff),shorter_after=sum(k<0 for k in diff),
           **{k:stats([z[k] for z in sub if valid(z[k])]) for k in ('M1','D1')})
    dec={}
    for k in ['d','r','h','longer','long']:
        def v(row):
            return int(row['d']>(0 if k=='longer' else 100)) if k in ('long','longer') else row[k]
        # Normalize new and common terms by the full target. Center entering/leaving rows against baseline mean.
        old=statistics.mean(v(z['M1']) for z in x);new=statistics.mean(v(z['D1']) for z in y)
        replace=sum(v(z['D1'])-v(z['M1']) for z in c)/len(y)
        add=sum(v(z['D1'])-old for z in y if not valid(z['M1']))/len(y)
        lost=sum(old-v(z['M1']) for z in x if not valid(z['D1']))/len(y)
        assert abs(new-old-replace-add-lost)<1e-8
        dec[k]=dict(only_M1=old,D1=new,change=new-old,replacement=replace,entered=add,dropped=lost)
    return dict(n=len(g),counts=cat,table=table,statistics=s,account=dec,m1_tie=sum(z['current_tie'] for z in g),m1_full=sum(z['current_all_5'] for z in g))
def main():
    z=run()
    parts={k:group(rows) for k,rows in [('all',z),('one_off',[u for u in z if u['single']]),('audited',[u for u in z if u['meta']]),('other',[u for u in z if not u['meta']])]}
    dump('past-rows.json',z);dump('past.json',dict(source=pin,groups=parts))
    for k,v in parts.items():print(k,v['n'],v['counts'],v['account']['d'])
if __name__=='__main__':main()
