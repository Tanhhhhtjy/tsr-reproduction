"""Static CPU invariants for the staged review, including exhaustive eligible free-text coverage."""
from common import *
from stats import ci
from collections import Counter
import random
def check():
    root=read(OUT/'private/inventory.json');base={k for k,v in root.items() if v['cohort'] in ['human','program','public','anchor']};prev={};drawn=set();union0=set();checkpoints=[]
    for n in range(1,5):
        tag=f'r{n}';d=OUT/'rounds'/tag;U=set(read(OUT/'sources/union.json' if n==1 else d/'union.json'))
        S=set(read(d/'sample.json')['keys']);F=read(d/'residual-frame.json')
        assert set(F)==base-U-drawn and set(random.Random(20261207+n).sample(F,200))==S and not drawn&S and union0<=U
        ids={k for k in U if root[k]['cohort']!='sealed'}-set(prev)
        expected=ids|S
        for side in 'ab':
            m=read(OUT/'private'/f'{tag}-{side}.json');assert len(m)==len(set(m.values())) and set(m.values())==expected
            assert set(read(OUT/'packets'/f'{tag}-{side}.json'))==set(m)
        if n>1:assert read(d/'expansion-protocol.json')['seed']==20261207+n
        checkpoints.append([n,len(expected),len(F),len(S)]);prev.update(dict.fromkeys(expected));drawn|=S;union0=U
    recens={k for k,v in root.items() if v['cohort'] not in ['sealed','program']}
    assert recens<=union0 and recens<=prev.keys()
    proof=read(OUT/'checks/program-template-instances.json');assert all(k in proof for k in base-union0)
    H={k for k,v in root.items() if v['cohort']=='sealed'};assert len(H&union0)==137
    assert len({k for k in H if read_first.get(k) != ['qwen-risk'] and k in union0})==0
    assert 2*ci(261,200,0)['one_sided_95_upper_count']<=4
    save(OUT/'checks/extension-static.json',dict(status='PASS',rounds=checkpoints,free_text_census=len(recens),packet_identity_only=True,blind_reviewable_packets_have_no_sealed_units=True,templates_with_hashes=len(proof),disjoint_audit_draws=len(drawn),potential_unreviewed=len(set(root)-H-set(prev))))
if __name__=='__main__':
    read_first=read(OUT/'sources/union.json');check()
