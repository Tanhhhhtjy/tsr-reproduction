"""Independent check of sensitivity with the pinned project selector and numeric surrogates only."""
from pathlib import Path
import hashlib,json,os,sys
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.nice(13); os.umask(0o077)
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT.parent/'judge-stage1-20261119/rebuild/src/frozen/src'
def digest(file):return hashlib.sha256(file.read_bytes()).hexdigest()
assert digest(SRC/'length_pairing.py')=='9af69ded1f0a230f620250e4276acfa9370ac8ea9d04e2c4048e084202d2e3d8'
sys.path.insert(0,str(SRC))
from length_pairing import select_first_distinct_pair
def read(p,h=None):
    path=ROOT/p
    if h is not None:assert digest(path)==h
    return json.loads(path.read_bytes())
def bank(aa):
    # Reproduce precisely the predicates used by the pinned policy: strip equality and raw length <= 2500.
    return dict(responses=[(' '*2501 if n>2500 else '')+str(k) for _,_,n,k in aa],scores=[s for _,s,_,_ in aa])
def outcome(current,past,future=None):
    x=select_first_distinct_pair(current,past,future,max_chosen_characters=2500)
    if not x['valid']:return None
    return tuple(int(x[k]['text'].strip()) for k in ('chosen','rejected'))
def replace(b,i,v):
    if v is None:return {k:seq[:i]+seq[i+1:] for k,seq in b.items()}
    scores=b['scores'][:]; scores[i]=v
    return dict(responses=b['responses'],scores=scores)
def go():
    signed=read('checks/necessity.json')
    first=read('results.json')
    total=0; lower=0; asked=0; edited=0; rowcount=0; invalid=0; stages=[]
    for y,stage in enumerate(signed['rounds']):
        assert first['stages'][y]['original']==stage['d2_sha']
        assert signed['inputs'][f'engineering/judge-stage1-20261119/rebuild/run/data/iter{y}/D1/train.json']==stage['d1_sha']
        checks=read(f'checks/necessary-{y}.json',stage['evidence'])
        rows=read(f'checks/iter{y}.json',first['stages'][y]['proof'])
        assert len(checks)==len(rows)==stage['n']==5000
        required={k:0 for k in stage['lower']}
        d1=d2=0
        for (a,b,c,meta,tag,plans),ref in zip(rows,checks):
            rowcount+=1
            if not y:assert a==b
            assert len(meta)==7
            aa,bb,cc=map(bank,(a,b,c))
            old=(outcome(aa,bb),outcome(aa,bb,cc))
            d1+=old[0] is not None; d2+=old[1] is not None
            ix={'Mi':a,'M0':b,'Mf':c}
            assert old[1]==(tuple(next(g for j,t,n,g in ix[k] if j==slot) for k,slot in tag) if tag else None)
            for name,role,data in [('current',a,aa),('past',b,bb),('future',c,cc)]:
                if name=='past' and not y:continue
                total+=7; invalid+=7-len(role)
                asked+=len(plans['lazy'][0]) if name=='future' else 7
                assert len(set(j for j,*_ in role))==len(role) and all(0<=j<7 for j,*_ in role)
                flags=[]
                for value in (0,5,None):
                    m1=m2=0
                    for pos,(j,s,n,g) in enumerate(role):
                        if value==s:continue
                        edited+=1
                        z=replace(data,pos,value)
                        u=z if name=='current' else aa
                        v=(z if name=='past' else bb) if y else u
                        w=z if name=='future' else cc
                        if name!='future' and outcome(u,v)!=old[0]:m1|=1<<j
                        if outcome(u,v,w)!=old[1]:m2|=1<<j
                    flags.append([m1,m2])
                assert flags==ref[name], (y,rowcount,name)
                need=0
                for m1,m2 in flags[:2]:need|=m1|m2
                assert not (flags[2][0]|flags[2][1]) & ~need
                if name=='future':
                    for query,_,_ in plans.values():
                        assert not need & ~sum(1<<j for j in set(query))
                required[name]+=need.bit_count()
        assert required=={k:v['either'] for k,v in stage['lower'].items()}
        lower+=sum(required.values())
        assert d1==stage['d1_retained'] and d2==first['stages'][y]['selection']['included']
        stages.append(dict(iteration=y,d1=d1,d2=d2,endpoint_witnessed=required))
    m=signed['summary']
    assert total==m['total'] and lower==m['known_necessary'] and asked==m['known_sufficient']
    assert asked-lower==m['max_further_removable'] and m['at_least_fraction_of_possible_savings']==(total-asked)/(total-lower)
    result=dict(verified=True,rows=rowcount,slots=total,baseline_invalid_skipped=invalid,nonidentity_substitutions=edited,necessary=lower,sufficient=asked,rounds=stages,
      exact_flag_differences=0,notes='Historical selector, surrogate lengths/classes, both D1/D2, slot-wise edits. Endpoints suffice for these witnesses.',
      script=digest(Path(__file__)),pin=digest(ROOT/'checks/necessity.json'))
    out=ROOT/'checks/independent-necessity.json'
    payload=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
    if out.exists():assert out.read_bytes()==payload
    else:
        assert not (ROOT/'SHA256SUMS').exists()
        with out.open('xb')as f:f.write(payload)
    print(json.dumps(result))
if __name__=='__main__':go()
