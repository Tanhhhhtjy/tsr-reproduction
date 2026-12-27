"""Add a generalized nomination rule after an adjudicated residual miss and draw a disjoint new audit."""
from common import *
from nominate import previous
from review_io import once,release
import random,re
def run(n):
    d=OUT/'rounds'/f'r{n}';z=OUT/'rounds'/f'r{n-1}';spec=read(d/'expansion-protocol.json')
    assert spec['implementation']==fh(OUT/'src/extend_after_miss.py') and spec['prior_audit']==fh(z/'fresh-audit-only.json') and spec['seed']==20261207+n
    old=read(z/'union.json');U={k:list(v) for k,v in old.items()};out={};rx={key:re.compile(pattern,re.I) for key,pattern in spec['rules'].items()}
    for c in records(True):
        hits=[]
        for field,txt in [('Q',c['question'])]+[(f'C{i}',s) for i,s in enumerate(c['targets'])]:
            for cat,reg in rx.items():
                m=reg.search(previous.normalized(txt))
                if m:hits.append([field,cat,th(m.group())])
        if hits:out[c['id']]=hits;U.setdefault(c['id'],[]).append(f'r{n}-domains')
    misses=read(z/'fresh-audit-only.json')['misses'];assert misses and set(misses)<=out.keys()
    for k in misses:U[k].append('previous-audit-confirmed')
    once(OUT/'sources'/f'r{n}-domains.json',out);once(d/'union.json',U)
    prior=set()
    for j in range(1,n):prior.update(read(OUT/'rounds'/f'r{j}/sample.json')['keys'])
    inv=read(OUT/'private/inventory.json');base={k for k,u in inv.items() if u['cohort'] in ('human','program','public','anchor')}
    remaining=sorted(base-set(U)-prior);known=sorted((base-set(U))&prior)
    once(d/'residual-frame.json',remaining)
    if len(remaining)<200:raise ValueError('INCOMPLETE: fresh residual < 200')
    draw=random.Random(spec['seed']).sample(remaining,200)
    once(d/'sample.json',dict(keys=draw,seed=spec['seed'],frame=fh(d/'residual-frame.json'),known_residual_ids=known))
    added={k for k in set(U)-set(old)-prior if not k.startswith('sealed/')}
    keys=sorted(added|set(draw))
    for side in 'ab':release(f'r{n}',side,keys)
    once(d/'status.json',dict(stage='BLIND_REVIEW',new_units_to_review=len(added),fresh_random_audit=200,newly_nominated=len(set(U)-set(old)),residual_previously_adjudicated_keep=len(known),fresh_frame=len(remaining),residual_total=len(known)+len(remaining),original_misses_caught_by_general_rules=len(misses),sealed_quarantined=sum(k.startswith('sealed/') for k in U),new_packet_size=len(keys)))
if __name__=='__main__':run(int(sys.argv[1]))
