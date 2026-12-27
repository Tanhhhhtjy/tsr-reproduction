"""CPU independent replay with immutable inputs, adjudications and schedule. Prints no source texts."""
from common import *
import hashlib,random,collections
from corpus import BLOCKS
from review_io import load_votes
def run():
    A=read(OUT/'private/inventory.json');frame=read(OUT/'checks/frame.json')
    old=read(PRE/'protocol-revised.json')
    assert fh(PRE/'protocol-revised.json')==PARENT
    assert fh(HOME/'protocol.json')==old['parent_frozen_sha256']
    for f,h in old['safety_revision']['artifacts'].items():assert fh(PRE/f)==h
    seen=set()
    for c in records(True):
        k=c['id'];assert k not in seen;seen.add(k)
        assert A[k]==dict(cohort=c['cohort'],keys=c['keys'],question=th(c['question']),targets=list(map(th,c['targets'])))
    assert seen==set(A)
    sources={s:set(read(OUT/'sources'/f'{s}.json')) for s in ['topics-combined','historical','refusal-combined','qwen-risk']}
    union=set.union(*sources.values());assert union==set(read(OUT/'sources/union.json'))
    residual=sorted(k for k,u in A.items() if u['cohort'] in ['human','program','public','anchor'] and k not in union)
    d=OUT/'rounds/r1';sample=random.Random(20261208).sample(residual,200)
    assert residual==read(d/'residual-frame.json') and sample==read(d/'sample.json')['keys']
    ac,bc=load_votes('r1','a'),load_votes('r1','b');dis={k for k in ac if ac[k]!=bc[k]};cc=load_votes('r1','c') if dis else {}
    assert cc.keys()==dis and set(ac)==set(bc)=={k for k in union if A[k]['cohort']!='sealed'}|set(sample)
    joined={k:ac[k] if k not in dis else cc[k] for k in ac};assert joined==read(d/'decisions.json')
    miss=[k for k in sample if joined[k]!='KEEP']
    data=dict(checked_utc=utc(),parent_hash=fh(HOME/'protocol.json'),v1_hash=PARENT,input_units=len(A),sources={s:len(v) for s,v in sources.items()},union=len(union),audit_population=len(residual),audit_sample=200,confirmed_misses=len(miss),blind_disputes=len(dis),reconstructed=True)
    if not miss:
        # A new exclusion propagates through all identical visible q+target references of both/all peers.
        expected=set(read(PRE/'exclusions.json')['excluded_units'])|{k for k,u in A.items() if u['cohort'].startswith('legacy_')}|{k for k in union if A[k]['cohort']=='sealed'}|{k for k,v in joined.items() if v!='KEEP'}
        m={}
        for k,u in A.items():
            for t in u['targets']:m.setdefault((u['question'],t),set()).add(k)
        changed=True
        while changed:
            n=len(expected)
            for ids in m.values():
                if expected&ids:expected.update(ids)
            changed=len(expected)!=n
        out=read(OUT/'exclusions.json');assert expected==set(out['excluded_units'])
        dropkeys={k for unit in expected for k in A[unit]['keys']};assert dropkeys==set(out['excluded_direction_ids'])
        original=read(BLOCKS);sched=read(OUT/'schedule-mask.json');assert len(original)==len(sched)==1277
        admitted_h=admitted_p=0
        for org,row in zip(original,sched):
            assert row['step']==org['step'] and len(row['human'])==4 and row['human_divisor']==4 and row['kl']==org['kl']
            for h,x in zip(org['human'],row['human']):
                assert all(x[f]==h[f] for f in ['position','row','weight','winner_slot'])
                assert x['safety_allowed']==(h['safety_mask'] and 'human/'+str(h['row']) not in expected)
                admitted_h+=x['safety_allowed']
            for x in row['program']:
                assert x['safety_allowed']==('program/'+x['view'] not in expected);admitted_p+=x['safety_allowed']
        assert (admitted_h,admitted_p)==(out['remaining_human'],out['remaining_program']) and 2*(admitted_h+admitted_p)==out['greedy_target']
        assert out['human_min_complete']==(4850*admitted_h+5104)//5105
        from admission import Admission
        guard=Admission.from_seal(fh(OUT/'protocol-revised-v2.json'))
        assert not dropkeys.intersection(guard.index)
        data.update(verified_mask=len(dropkeys),checked_steps=1277,n_remaining_human=admitted_h,n_remaining_program=admitted_p)
    save(OUT/'checks/independent-verification.json',data)
if __name__=='__main__':run()
