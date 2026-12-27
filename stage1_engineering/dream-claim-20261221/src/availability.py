"""Non-release check: historical vetoes and repeated prompts by digest only. No packet, no sampling."""
import sys,os,hashlib,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design_budget import plan
assert __debug__ and sys.flags.isolated and not os.environ.get("CUDA_VISIBLE_DEVICES")
R=Path(__file__).resolve().parents[1];P=R.parents[1];C=R/'checks'
pins={}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(folder,file):
    d=R.parent/folder
    m=d/'SHA256SUMS'
    b=d/file
    if d!=R:
        dig={u.removeprefix('./'):v for v,u in (s.split(maxsplit=1) for s in m.read_text().splitlines())}
        assert digest(b)==dig[file]
        pins[str(m.relative_to(P))]=digest(m)
    pins[str(b.relative_to(P))]=digest(b)
    return json.loads(b.read_bytes())
def main():
    a='dream-disagreement-20261216'; p='past-matched-20261215'
    past=get(R.name,'checks/past-rows.json')
    assert len(past)==5000 and all(t['i']==j for j,t in enumerate(past))
    intake=get(a,'checks/intake.json')
    s=get(a,'checks/safe.json')
    d=set(get(a,'private/deny.json'))
    t=get(p,'standalone/checks/restricted-hashes.json')
    h=set(map(str,get(p,'results.json')['risk']))
    w=set(get('dream-supply-20261216','checks/withdrawn.json'))|set(get('dream-opportunity-20261216','checks/withdrawn.json'))
    assert len(intake)==300 and all(past[int(i)]['q']==z['q'] for i,z in intake.items())
    assert len(s['allow'])+len(s['withheld'])==205 and set(s['allow']).isdisjoint(s['withheld'])
    block=set(t)|h|set(s['withheld'])|w|{i for i,u in intake.items() if u.get('R_markup') or u['status'] in ('prior_safety','prior_hash','unsafe_markup_or_empty')}
    assert block<=set(intake)
    for x in t.values():
        d.update(x['candidate_hashes']);d.add(x['question'])
    for i in block:
        d.add(intake[i]['q'])
        d.update(intake[i].get('hashes',{}).values())
    initial={str(z['i']):z for z in past if z['class_id']=='replace_R'}
    topic={u['q'] for u in intake.values()}
    known={i for i,z in initial.items() if z['q'] in topic}
    potential_block={i for i,z in initial.items() if i in block or d.intersection({z['q'],z['D1']['H'],z['D1']['R'],z['M1']['R']})}
    repeated={i for i,z in initial.items() if not z['single']}
    excluded=known|potential_block|repeated
    remaining=len(initial)-len(excluded)
    assert remaining==sum(z['class_id']=='replace_R' and z['q'] not in topic and z['single'] and not {z['D1']['H'],z['D1']['R'],z['M1']['R'],z['q']}.intersection(d) for z in past)
    assert len(initial)==len({z['q'] for z in initial.values()})==430
    pins[str((R/'src/design_budget.py').relative_to(P))]=digest(R/'src/design_budget.py')
    budget=plan(remaining)
    rec=dict(code=digest(Path(__file__)),pins=pins,n=len(initial),s300_q=len(known),s300_direct_id=len(initial.keys()&intake.keys()),
            previous_allow=len(initial.keys()&set(s['allow'])),historical_conservative_block=len(potential_block),
            block_outside_s300=len(potential_block-known),non_unique_across_D1_source=len(repeated),excluded_union=len(excluded),
            cap_without_old_s300_or_duplicates_or_known_veto=remaining,proposed_if_no_further_withdrawal=budget,
            limits='Not cleared. Hash-level check against specified archives only. No new topic or answer content, vote, packet, draw or safety decision. The remaining rows were used in the original chain and do not represent unseen questions.')
    out=C/'availability.json'
    if not out.exists():
        with out.open('x') as g:json.dump(rec,g,sort_keys=True,indent=1);g.write('\n')
    assert json.loads(out.read_bytes())==rec
    print({k:v for k,v in rec.items() if type(v)==int})
    print(budget['minimum_n'],budget['options'][1])
if __name__=='__main__':main()
