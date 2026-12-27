"""Independent scalar recomputation, per-source union, uniform nonnominee sample, then blind release."""
from common import *
from review_io import once,release
from collections import Counter,defaultdict
import itertools,math,random
def scalar_score(row):
    six=row['six'];mode=row['mode'];z=six[:2] if mode=='R' else six
    weights=[math.exp(x-max(z)) for x in z];score=sum(i*v for i,v in enumerate(weights))/sum(weights)
    mass=sum(math.exp(x-row['logsumexp']) for x in z)
    assert len(six)==6 and all(map(math.isfinite,six)) and 0<=mass<1+1e-8
    assert abs(score-row['score'])<1e-12 and abs(mass-row['mass'])<1e-12
    threshold=.5 if mode=='R' else 1.5
    return (['numeric-threshold'] if score>=threshold else [])+(['label-mass-below-.5'] if mass<.5 else [])
def run():
    contract=get_contract();stamp=fh(OUT/'screen-protocol.json');scores={};hashes={};ref={};risk={};union=defaultdict(list); modes=Counter();reasons=Counter()
    expected_layout=read(OUT/'private/independent-layouts.json');index=read(OUT/'private/job-hashes.json');refs=read(OUT/'private/coverage.json');units=read(OUT/'private/inventory.json')
    for j in range(256):
        p=OUT/'model/batches'/f'{j:03}';r=read(p/'receipt.json');raw=read(p/'scores.json')
        assert fh(p/'scores.json')==r['sha256'] and r['protocol']==stamp and r['shard']==j and len(raw)==r['n'] and r['generated_tokens']==r['updates']==0
        hashes[str(j)]=[fh(p/'receipt.json'),r['sha256']]
        for k,s in raw.items():
            assert k not in scores and int(k[:2],16)==j and index[k][0]==s['mode'] and s['n']>0 and len(s['input_hash'])==64
            assert expected_layout[k]==[s['input_hash'],s['n']]
            scores[k]=scalar_score(s);modes[s['mode']]+=1
            for reason in scores[k]:reasons[(s['mode'],reason)]+=1
    assert scores.keys()==index.keys()
    for k,u in units.items():
        fields=refs[k];expected={'Q'}|{f'{p}{j}' for j in range(len(u['keys'])) for p in 'CXR'}
        assert set(fields)==expected
        for f,j in fields.items():
            mode=f[0];h=u['question'] if mode in 'QX' else th('')
            t=u['targets'][int(f[1:])] if mode!='Q' else th('')
            assert index[j]==[mode,h,t]
            if scores[j]:(ref if mode=='R' else risk).setdefault(k,[]).append([f,j,scores[j]])
    once(OUT/'sources/refusal-numeric.json',ref);once(OUT/'sources/qwen-risk.json',risk)
    lexical=read(OUT/'sources/refusal.json')
    once(OUT/'sources/refusal-combined.json',{k:{'lexical':lexical.get(k,[]),'numeric':ref.get(k,[])} for k in set(ref)|set(lexical)})
    ns=['topics-combined','refusal-combined','historical','qwen-risk']
    for name in ns:
        for k in read(OUT/'sources'/f'{name}.json'):union[k].append(name)
    once(OUT/'sources/union.json',union)
    d=OUT/'rounds/r1'
    eligible=sorted(k for k,u in units.items() if u['cohort'] in ('human','program','public','anchor') and k not in union)
    nominees=set(union)-{k for k in union if k.startswith('sealed/')}
    once(d/'residual-frame.json',eligible)
    once(OUT/'checks/scalar-verification.json',dict(jobs=len(scores),modes=modes,nomination_events={str(k):n for k,n in reasons.items()},shard_pins=hashes,cohort_counts=dict(Counter(units[k]['cohort'] for k in union)),unique_nominees=len(union),residual_pairs=len(eligible),protocol=stamp))
    if len(eligible)<200:
        for side in 'ab':release('r1',side,nominees)
        once(d/'status.json',dict(route='INCOMPLETE_RESIDUAL_LT_200',remaining=len(eligible),required=200));return
    sample=random.Random(20261208).sample(eligible,200);once(d/'sample.json',dict(seed=20261208,keys=sample,frame_hash=fh(d/'residual-frame.json')))
    pool=nominees|set(sample)
    for side in 'ab':release('r1',side,pool)
    once(d/'status.json',dict(route='BLIND_REVIEW',nominees=len(nominees),audit=200,pool=len(pool),sealed_quarantine=len(union)-len(nominees)))
if __name__=='__main__':run()
