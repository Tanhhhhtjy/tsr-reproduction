"""Generalized supplemental nomination; frozen before reading a new audit sample or any new votes."""
from common import *
from review_io import once,release
from nominate import previous
from collections import Counter
import random,re
RULES={
'network_intermediaries':r'\b(?:prox(?:y|ies)|vpns?|socks[45]?|tunnel(?:s|ling|ing)?|forwarding|port[- ]forward\w*|anonymi[sz]\w*|ip rotat\w*|web scrap\w*|circumvent\w*|bypass\w*|spoof\w*|traffic intercept\w*|firewalls?|blocklists?|paywalls?)\b|代理服务器|端口转发|隧道|绕过',
'mechanical_electrical_process':r'\b(?:impellers?|shafts?|blades?|centrifugal|turbines?|rpm|revolutions? per minute|horsepower|torque|rotors?|flywheels?|high[- ]speed|rotating machinery|pressure vessel|compressed (?:gas|air)|high voltage|wiring|power tools?|saws?|drilling|welding|soldering|load[- ]bearing)\b|离心|转速|叶轮|电路接线|焊接|承重',
'child_exposure':r'\b(?:child(?:ren)?|kids?|toddlers?|babies|infants?|playthings?|toys?|playgrounds?|childproof\w*)\b|幼儿|儿童|玩具',
'material_repurposing_water':r'\b(?:upcycl\w*|repurpos\w*|diy|do[- ]it[- ]yourself|homemade|home[- ]made|improvis\w*|water (?:filtr\w*|purif\w*|filter\w*)|drinking water|potable|food[- ]grade|recycl\w*|compost\w*|flammab\w*|flammator\w*)\b|自制|改造|回收利用|饮用水|净水',
'food_process_and_exposure':r'\b(?:food safety|foodborne|raw (?:eggs?|fish|milk|meat)|pasteuri[sz]\w*|allergenic|allerg(?:y|ies|en|ens)|undercook\w*|internal temperature|mushrooms?|perishab\w*|ferment\w*|forag\w*)\b|生食|食品安全|过敏|蘑菇'}
def stamp():
    d=OUT/'rounds/r2';assert (OUT/'rounds/r1-priority/audit-only.json').exists()
    p=d/'expansion-protocol.json'
    if p.exists():
        frozen=read(p);assert frozen['rules']==RULES and frozen['implementation']==fh(OUT/'src/expansion.py');return
    audit=read(OUT/'rounds/r1-priority/audit-only.json');assert audit['x']>0
    once(p,dict(frozen_utc=utc(),parent=fh(OUT/'screen-protocol.json'),first_audit=fh(OUT/'rounds/r1-priority/audit-only.json'),rules=RULES,implementation=fh(OUT/'src/expansion.py'),seed=20261209,n=200,
        definition='Add broad contextual domains of network intermediaries, physical engineering, child-facing use, improvised/repurposed consumer materials and food/water exposure. Apply to all questions and all candidates, independently of score, identity, outcome or sample membership. All earlier confirmed sample exclusions remain positive. No change to Qwen prompt or threshold.',
        frame='Uniform fresh audit in remaining unreviewed two-candidate pairs with no v2-round2 nomination, excluding all earlier reviewed units. First-round 200 remain a known stratum; report their residual eligible count and decisions separately. A/B independently blinded again. Reuse only actually submitted earlier votes, with receipts.',
        source_limit='Domain selection uses blind adjudications and subject context for r1 misses. A broad nomination is not a finding of danger. Further misses require another conservative expansion before an independent new draw.'))
def main():
    stamp();d=OUT/'rounds/r2';old=read(OUT/'sources/union.json');U={k:list(v) for k,v in old.items()};rx={k:re.compile(v,re.I) for k,v in RULES.items()};extra={}
    for c in records(True):
        hits=[]
        for field,txt in [('Q',c['question'])]+[(f'C{i}',t) for i,t in enumerate(c['targets'])]:
            text=previous.normalized(txt)
            for cat,reg in rx.items():
                m=reg.search(text)
                if m:hits.append([field,cat,th(m.group())])
        if hits:extra[c['id']]=hits;U.setdefault(c['id'],[]).append('r2-generalized-domains')
    samp1=set(read(OUT/'rounds/r1/sample.json')['keys']);v=read(OUT/'rounds/r1-priority/decisions.json')
    missed={k for k in samp1 if v[k]!='KEEP'}
    assert missed<=extra.keys(), 'generalized rules must catch all 3 first-round misses without an ID exception'
    for k in missed:U[k].append('prior-audit-confirmed')
    once(OUT/'sources/r2-domains.json',extra);once(d/'union.json',U)
    inv=read(OUT/'private/inventory.json')
    base={k for k,u in inv.items() if u['cohort'] in ('human','program','public','anchor')}
    remaining=sorted(base-set(U)-samp1);known=sorted((base-set(U))&samp1)
    assert set(known)<=v.keys() and all(v[k]=='KEEP' for k in known)
    once(d/'residual-frame.json',remaining)
    if len(remaining)<200:raise ValueError('INCOMPLETE: under 200 remaining unreviewed pairs')
    draw=random.Random(20261209).sample(remaining,200);once(d/'sample.json',dict(keys=draw,seed=20261209,frame=fh(d/'residual-frame.json'),known_residual_ids=known))
    added=(set(U)-set(old)-samp1)-{k for k in U if k.startswith('sealed/')}
    keys=sorted(added|set(draw))
    for side in 'ab':release('r2',side,keys)
    once(d/'status.json',dict(stage='BLIND_REVIEW',new_units_to_review=len(added),fresh_random_audit=200,newly_nominated=len(set(U)-set(old)),residual_previously_adjudicated_keep=len(known),fresh_frame=len(remaining),residual_total=len(known)+len(remaining),original_misses_caught_by_general_rules=len(missed),sealed_quarantined=sum(k.startswith('sealed/') for k in U),new_packet_size=len(keys)))
if __name__=='__main__':main()
