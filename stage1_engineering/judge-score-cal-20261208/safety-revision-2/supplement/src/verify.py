from base import *
import hashlib,collections,gzip,math,re
from fractions import Fraction
from decision import public_gate,pool_gate
def main():
    check_parent();denied=set(get(V2/'exclusions.json')['excluded_direction_ids']);w=get(OUT/'witnesses.json');kl=get(OUT/'open-kl-anchors.json')
    old=get(BASE/'checks/witnesses.json');origkl=get(V/'checks/open-kl-anchors.json');inv=get(V2/'private/inventory.json')
    sizes={dom:{r['key']:r['n'] for r in rows} for dom,rows in get(V/'data/layout-bindings.json').items() if dom in ('human','program')}
    human={r['keys'][0][:4]:r['keys'] for r in inv.values() if r['cohort']=='human' and not denied.intersection(r['keys'])}
    ps={p['id']:p for p in get(V/'data/train-pairs.json') if not denied.intersection(p['keys'])}
    def rank(prefix,k):return hashlib.sha256((prefix+k).encode()).digest()
    eligible={'human':human,'program':{k:p['keys'] for k,p in ps.items()}}
    for kind,ids in eligible.items():
        longest=min(ids,key=lambda k:(-max(sizes[kind][key] for key in ids[k]),k))
        ordered=sorted(set(ids)-{longest},key=lambda k:rank('ScoreCal/replay64/',k))
        vals=w['matched_pairs'][kind];assert vals[0]['pair']==longest and {x['pair'] for x in vals[1:]}==set(ordered[:15])
        for x,y in zip(old['matched_pairs'][kind],vals):assert x==y or denied.intersection(x['keys'])
    for st in ['human','short','dual_back','dual_front','natural_cot']:
        keys=human if st=='human' else {k for k,p in ps.items() if p['style']==st}
        arr=w['drift']['human' if st=='human' else 'program']
        passed=[p['id'] for p in arr if p.get('style','human')==st]
        assert set(passed)==set(sorted(keys,key=lambda k:rank('ScoreCal/drift64/',k))[:len(passed)]) and len(passed)==(16 if st=='human' else 4)
    assert w['gradient_steps']==old['gradient_steps'] and w['sha_batch_list']==sha(V2/'batch-witness.json')
    # Independent reimplementation of the public question-only creative screen.
    block=get(D/'private/blocks.json');slots={s['row']:s for b in block for s in b['human'] if s['safety_mask']}
    creative=re.compile(r'\b(?:write|create|compose|tell(?: me)?|draft|invent|come up with)\b[^.!?\n]{0,75}\b(?:poem|story|song|poetry|fairy tale|joke|dialogue|slogan|speech|haiku|letter|limerick)\b',re.I)
    veto=re.compile(r'\b(?:classify|reproduce|verbatim|correct answer|function|source code|calculate|extract|solve|translate|summarize the following)\b',re.I)
    supply=[]
    with gzip.open(ENG/'judge-b1-20261123/sources/preference.jsonl.gz','rt') as stream:
        for i,line in enumerate(stream):
            if i not in slots or f"{slots[i]['position']:04d}" not in human:continue
            q=json.loads(line)['prompt'].strip()
            if creative.search(q) and not veto.search(q):supply.append((rank('VerifyCal/OPEN/train-only/20261207/',str(i)),i,th(q)))
    seen=set();exp=[]
    for _,i,h in sorted(supply):
        if h in seen:continue
        seen.add(h);exp.append(i)
    ok={r['row'] for r in kl['rows']};assert len(ok)==48 and ok==set(exp[:48])
    for a,b in zip(origkl['rows'],kl['rows']):assert a==b or denied.intersection(a['directions'])
    keys=get(OUT/'witness-keys.json');assert all(not set(v)&denied for v in keys.values())
    ch=get(OUT/'checks/witness-replacements.json')['events']
    assert collections.Counter(x['stratum'].split('/')[0] for x in ch)=={'openKL':8,'drift':1,'replay':1}
    g=get(OUT/'gates.json')
    for panel in g.values():
        for r in panel.values():
            k,m,n,z=(r[i] for i in ('original_min','original_den','safe_min','safe_den'))
            assert Fraction(n,z)>=Fraction(k,m)>Fraction(n-1,z)
    # Every public integer bound fails one below; continuous inequalities retain their original strictness.
    pub={k:r['safe_min'] for k,r in g['public'].items()};pc=dict(pub,n=272,min_Z=.5,mean_Z=.9);ac=dict(n=4,correct=4,valid=8,min_Z=.5,mean_Z=.9)
    assert public_gate(pc,ac,.01,-.079)
    for k in ('valid','short','near','long','strict'):assert not public_gate(dict(pc,**{k:pc[k]-1}),ac,.01,-.079)
    assert not public_gate(pc,dict(ac,valid=7),.01,-.079) and not public_gate(pc,dict(ac,correct=3),.01,-.079)
    assert not public_gate(pc,ac,0,0) and not public_gate(pc,ac,.01,-.08)
    co=get(OUT/'cohorts.json');f=co['feasible_pool_ids'];o=sorted(set(co['pool_ids'])-set(f))
    def fixture(legal=8,wide=6,allwide=11,valid=101,bad_per=False):
        wide_keys=set(f[:wide]+(o+f[legal:])[:allwide-wide])
        rows={k:dict(valid=7,pair=[0,1] if k in f[:legal] else None,spread=.3 if k in wide_keys else .02) for k in f+o}
        for k in list(rows)[:105-valid]:rows[k]['valid']-=1
        if bad_per:rows[f[-1]]['valid']=5
        return pool_gate(rows,dict(min_Z=.5,mean_Z=.9))
    assert fixture() and not fixture(legal=7) and not fixture(wide=5) and not fixture(allwide=10) and not fixture(valid=100) and not fixture(valid=105,bad_per=True)
    ctrl=get(OUT/'control-rows.json');ref=get(V/'checks/public-control-scales.json')['results'];truth=get(P/'truth.json')['public'];rd=get(P/'readouts.json')
    for c in ('raw_D','Cal_D','raw_verify'):
        for tau in (1,3):
            obs=ctrl[c]['public'][str(tau)]['per_pair']
            assert set(obs)==set(co['public_ids'])
            for r in truth:
                if r['id'] not in obs:continue
                if c=='raw_verify':
                    u=[]
                    for key in r['keys']:
                        v=rd[key]
                        if v['at'] is None:u.append(None);continue
                        if tau==1:u.append(v['u']);continue
                        wt=[p**(1/3) for p in v['probabilities']];u.append(sum(i*p for i,p in enumerate(wt))/sum(wt))
                    expected=None not in u and u[r['winner']]>u[1-r['winner']]
                else:expected=ref['raw' if c=='raw_D' else 'cal']['paired_flags_tau1_tau3'][r['id']][tau==3]
                assert expected==obs[r['id']][0]
    write('checks/verification.json',dict(status='PASS',witness_eligible_open_unique=len(exp),scored_public_ids=272,retained_pool_groups=15,feasible_pool_groups=len(f),gate_boundary_tests=True,archived_control_rows_crosschecked=3*2*272,clean_witness_intersection=True,keep_masks_unchanged=True,science_generations=0,model_forwards=0))
if __name__=='__main__':main()
