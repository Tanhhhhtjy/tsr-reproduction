from common import *
from review_io import load_votes
from corpus import BLOCKS
from collections import Counter
from stats import ci
import random
def main(rr):
    inv=read(OUT/'private/inventory.json');parent=read(PRE/'protocol-revised.json')
    A={k for k,u in inv.items() if u['cohort'] in ('human','program','public','anchor')}
    prev=set();allvotes={};old_union=set()
    stats={}
    for n in range(1,int(rr[1:])+1):
        r=f'r{n}';d=OUT/'rounds'/r
        a=load_votes(r,'a');b=load_votes(r,'b');changes={k for k in a if a[k]!=b[k]};assert a.keys()==b.keys()
        c=load_votes(r,'c') if changes else {};assert c.keys()==changes
        v={k:a[k] if k not in c else c[k] for k in a};assert v==read(d/'decisions.json') and not set(v)&allvotes.keys()
        U=set(read(OUT/'sources/union.json' if n==1 else d/'union.json'));assert old_union<=U
        F=sorted(A-U-prev);s=random.Random(20261207+n).sample(F,200)
        assert read(d/'sample.json')['keys']==s and F==read(d/'residual-frame.json') and set(s).isdisjoint(prev)
        needed={k for k in U if not k.startswith('sealed/')}-set(allvotes)
        assert set(v)==needed|set(s)
        stats[r]=dict(nominated=len(U),verified_pairs=len(v),audited=200,disputes=len(c),audit_misses=sum(v[k]!='KEEP' for k in s))
        allvotes.update(v);prev.update(s);old_union=U
    assert not stats[rr]['audit_misses']
    assert read(OUT/'joined/all-reviewed.json')==allvotes
    seed={k for k,v in allvotes.items() if v!='KEEP'}|set(read(PRE/'exclusions.json')['excluded_units'])|{k for k in inv if k.startswith('legacy_')}|{k for k in U if k.startswith('sealed/')}
    by_hash={}
    for k,u in inv.items():
        for t in u['targets']:by_hash.setdefault((u['question'],t),set()).add(k)
    expected=set(seed)
    while True:
        nxt=set(expected)
        for group in by_hash.values():
            if group&expected:nxt.update(group)
        if expected==nxt:break
        expected=nxt
    e=read(OUT/'exclusions.json');assert expected==set(e['excluded_units'])
    keys={v for k in expected for v in inv[k]['keys']};assert keys==set(e['excluded_direction_ids'])
    weights=read(BLOCKS);sched=read(OUT/'schedule-mask.json');assert len(sched)==len(weights)==1277
    H=P=0;views=set()
    for org,b in zip(weights,sched):
        assert org['step']==b['step'] and org['kl']==b['kl'] and len(b['human'])==b['human_divisor']==4
        for x,y in zip(org['human'],b['human']):
            assert all(x[k]==y[k] for k in ('position','row','winner_slot','weight'))
            assert y['safety_allowed']==(x['safety_mask'] and ('human/'+str(x['row']) not in expected))
            H+=y['safety_allowed']
        for y in b['program']:
            assert y['view'] not in views;views.add(y['view'])
            assert y['safety_allowed']==('program/'+y['view'] not in expected);P+=y['safety_allowed']
    assert len(views)==1152
    assert H==e['remaining_human'] and P==e['remaining_program'] and (4850*H+5104)//5105==e['human_min_complete'] and 2*(H+P)==e['greedy_target']
    from admission import Admission
    allow=Admission.from_seal(fh(OUT/'protocol-revised-v2.json'))
    assert not set(allow.index)&keys and len(set(allow.index))==sum(len(u['keys']) for k,u in inv.items() if k not in expected)
    assert fh(PRE/'protocol-revised.json')==PARENT and all(fh(PRE/f)==h for f,h in parent['safety_revision']['artifacts'].items())
    save(OUT/'checks/independent-final.json',dict(utc=utc(),stage='CPU_FINAL',rounds=stats,actual_reviewed=len(allvotes),original_slots_checked=4*1277,program_view_slots_checked=len(views),excluded_units=len(expected),excluded_keys=len(keys),parent=fh(PRE/'protocol-revised.json'),revision=fh(OUT/'protocol-revised-v2.json'),admitted_direction_count=len(allow.index),no_research_runs=True))
if __name__=='__main__':main(sys.argv[1])
