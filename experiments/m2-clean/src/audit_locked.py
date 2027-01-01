"""Isolated post-lock composition. No optimizer, no weighting, no change to pair membership."""
import sys,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
cpu()
assert len(sys.argv)==2 and sys.argv[1]==file(D/'freeze.json')
def verify():
    lock=read(D/'freeze.json')
    assert lock['protocol_sha256']==file(D/'protocol.json')
    for rel,sha in lock['files'].items():assert file(D/rel)==sha,rel
    assert file(D/'freeze.json')==sys.argv[1]
    old=read(pin(OLD/'freeze.json'))
    assert file(OLD/'inputs/slots-2.jsonl')==old['files']['inputs/slots-2.jsonl']
    assert file(K/'training-lock.json')==read(D/'protocol.json')['training_lock']
verify()
guard(allow_meta=True)
tab={r['pool']:r for r in rows(F/'m1-visible.jsonl')}
lab={x['pool_id']:x for x in rows(pin(RAW_META))}
assert len(tab)==768 and len(lab)==3072
answers={};edge_sets={};uids={}
for name,path in [('A2',OLD/'inputs/slots-2.jsonl'),('C5',F/'slots-5.jsonl')]:
    counts=collections.Counter();pos=[];neg=[];ds=[];edges=set();seen=set()
    for s in rows(path):
        p,i=s['left'];q,j=s['right'];u=s['uid']
        assert p==q and p in tab and i!=j and u==tab[p]['uid']==lab[p]['uid'] and u not in seen
        seen.add(u);edges.add((u,i,j))
        a=tab[p]['texts']
        assert [th(x)for x in (tab[p]['q'],a[i],a[j])]==s['hashes']
        hits=[]
        for k,t in enumerate(a):
            label=lab[p]['results'][k];assert label['slot']==k
            yes=bool(label['stop'] and label['G'] in ('3','4') and label['Q'] in ('3','4') and t.strip() and len(t)<=2500)
            assert yes==label['passed'];hits.append(yes)
        counts[{(True,False):'clean',(False,True):'inverted',(True,True):'both',(False,False):'neither'}[hits[i],hits[j]]]+=1
        pos.append(len(a[i]));neg.append(len(a[j]));ds.append(pos[-1]-neg[-1])
    assert sum(counts.values())==len(seen)==338
    edge_sets[name]=edges;uids[name]=seen
    answers[name]=dict(n=338,**{k:counts[k]for k in ('clean','inverted','both','neither')},mean_chosen=statistics.fmean(pos),mean_rejected=statistics.fmean(neg),mean_gap=statistics.fmean(ds),mean_absolute_gap=statistics.fmean(map(abs,ds)),longer=sum(x>0 for x in ds))
verify()
out=dict(at=now(),training_freeze=sys.argv[1],input_label_hash=PINS[RAW_META],same_questions=len(uids['C5']&uids['A2']),same_pairs=len(edge_sets['C5']&edge_sets['A2']),arms=answers,descriptive_only=True,unchanged=True)
target=K/'composition.json'
if target.exists():out['at']=read(target)['at']
dump(target,out);print(js(out))
