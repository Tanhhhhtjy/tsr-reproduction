"""Training-side D5 splits. Only digest registries are consulted for protected panels."""
import sys,re,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from program import *
def urls(r):
    return {th(norm(t)) for t in (r['question'],*r.get('candidates',[]),*re.split(r'(?i)<extra_id_1>(?:User|Assistant)\s*\n',r['question'])) if t.strip()}
def registry():
    old=read(D0/'PERMANENT_EXCLUSIONS.json')
    assert hashfile(D0/'PERMANENT_EXCLUSIONS.json')=='05f4cc9baad3acc6994160201035773b400fd656cc9dbdaa024cc170a21b202b'
    assert hashfile(D1/'protocol.json')=='2500c507ee1bfe3f126e27d50ce9cbdabbff18a7a108e7f367004328f93d2375'
    assert hashfile(FIT/'protocol-draft.json')=='d38604de89ef4791a5f35e913c85baa29116a2c27e3d388fae9c72b85f351b63'
    d1=read(D1/'PERMANENT_EXCLUSIONS.json')
    assert hashfile(D1/'PERMANENT_EXCLUSIONS.json')==read(D1/'protocol.json')['inputs']['PERMANENT_EXCLUSIONS.json']
    ban=set(old['normalized_text_sha256']+d1['normalized_text_sha256'])
    train=read(FIT/'private/program.json');hp=read(FIT/'private/people.json')
    assert idh(train)==read(D1/'checks/program-splits.json')['reservations']['fit'] and len(train)==576
    assert hashfile(FIT/'private/people.json')==read(FIT/'checks/people.json')['sha256'] and len(hp)==1536
    for x in [*train.values(),*hp.values(),*read(D0/'private/human.json').values(),*read(D1/'private/witness-human.json').values(),*read(D1/'private/discard-human.json').values()]:ban.update(urls(x))
    prior=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    for t in read(D1/'private/general.json').values():
        for v in [prior.decode(t['prefix'],skip_special_tokens=False).split('<|im_start|>user\n')[-1].split('<|im_end|>')[0],prior.decode(t['target'])]:ban.add(th(norm(v)))
    roots=set(old['ancestors']+old['program_sources']+d1['program_roots']+d1['program_sources']+[z['root']for z in train.values()]+list(read(VER/'data/pilot.json')))
    # These ledgers carry digest strings, no sealed questions or predictions.
    pp=E/'judge-pairwise-probe-20261209/pair-index.jsonl'
    dd=E/'judge-diverse-pool-20261212/resumed/release/comparison-layouts.jsonl'
    a=[json.loads(v)for v in pp.read_bytes().splitlines()]
    b=[json.loads(v)for v in dd.read_bytes().splitlines()]
    sig={t for u in a for t in [u['question_sha256'],*u['candidate_sha256']]}|{t for u in b for t in u['texts']}
    assert len(a)==975 and len(b)==602 and all(re.fullmatch('[a-f0-9]{64}',t) for t in sig)
    # Diverse questions were all taken from those same protected public and pool questions.
    d2=read(D.parent/'d2/PERMANENT_EXCLUSIONS.json')
    ban.update(d2['normalized_text_sha256']);roots.update(d2['program_sources']+d2['program_roots'])
    old5=D.parent/'d4/PERMANENT_EXCLUSIONS.json'
    assert hashfile(old5)=='a61d9f3b25a7f8e0672f30315beb3717b7c815e280c59e5841946a90fa655fad'
    d3=read(old5)
    assert len(set(d3['normalized_text_sha256']))==1103
    ban.update(d3['normalized_text_sha256']);roots.update(d3['program_sources']+d3['program_roots'])
    for filename in ['human-eligible','review-expanded','../v3r/private/near-kept']:
        for row in read(FIT/'private'/(filename+'.json')).values():ban.update(urls(row))
    return ban,roots,sig,dict(fences={str(z.relative_to(ROOT)):hashfile(z) for z in (pp,dd,old5,D.parent/'d2/PERMANENT_EXCLUSIONS.json',D0/'PERMANENT_EXCLUSIONS.json',D1/'PERMANENT_EXCLUSIONS.json',FIT/'private/program.json',FIT/'private/people.json',D1/'private/general.json',VER/'checks/data-fence.json')},panel_digests=len(sig),held_pair_rows=len(a),diverse_layouts=len(b),normalized_prior=len(ban))
def names(s):
    return {th(norm(t))for r in s['rows']for t in (r['question'],*r['slots'])}
def unpack(rows):
    out={}
    for s in rows:
        for r in s['rows']:
            checks=[claim(r['question'],a)for a in r['slots']]
            out[r['id']]=dict(source=s['source'],root=s.get('parent_source',s['source']),style=s['style'],
                family=s['family'],variant=r['variant'],winner=r['slot'],claims=[t[1]for t in checks],
                positions=[t[2]for t in checks],gold=r['value'],question=r['question'],candidates=r['slots'])
    return out
def create():
    clear_devices()
    used,roots,sig,prov=registry()
    mask,z,safe=supply();safe_p={p['view']for b in mask for p in b['program']if p['safety_allowed']}
    assert len(safe_p)==1152
    old=read(VER/'data/train-sources.json');known=set().union(*(names(x)for x in old))|used
    tk=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    stats={}
    remaining=[x['source'] for x in old if x['source'] not in roots and x.get('parent_source') not in roots and not used&names(x) and sum(map(lexical,x['rows']))==0]
    write(D/'checks/legacy-supply.json',dict(before=len(old),unused=len(remaining),action='new deterministic instances, two readers, no recycled IDs'))
    assert not remaining
    def ok(s):return all(th(x) not in sig for r in s['rows'] for x in (r['question'],*r['slots']))
    # 13 families, 48 roots. Each of four distinct families skips one different style.
    families=OLD+PROXY+('quorum4',)
    absent=set(zip(sorted(families,key=lambda k:order('omit-one',k))[:4],STYLES))
    for j,nm in enumerate(['witness','discard']):
        rows=[]
        # Fresh deterministic draws from the audited training grammars; the legacy bank is exhausted.
        for f in (families if nm=='discard' else ('studio','courier','unless_mutex','odd3','quorum4','net_packs')):
            for i in (range(8,12)if nm=='discard'else range(8)):
                if nm=='discard' and (f,STYLES[i%4])in absent:continue
                for a in range(8192):
                    t=proxy(f,i,a)
                    if not t or not ok(t) or names(t)&known or len(names(t))!=4 or any(map(lexical,t['rows'])):continue
                    if any(len({len(tk.encode(y,add_special_tokens=False).ids)for y in r['slots']})!=1 for r in t['rows']):continue
                    used.update(names(t));known.update(names(t));rows.append(t);break
                else:raise RuntimeError((nm,f,i))
        result=inspect(rows,tk)
        if j:
            assert len(rows)==48 and sorted(result['family_counts'].values())==[3]*4+[4]*9
            assert Counter(x['style']for x in rows)=={k:12 for k in STYLES}
            result['omitted_for_balance']=sorted(absent)
        store=unpack(rows);write(PRIV/(nm+'-program.json'),store)
        stats[nm]=dict(**result,views_digest=idh(store))
    write(D/'checks/program.json',dict(**prov,groups=stats,overlap=0))
    print('program checks',[(k,v['sources'],v['views'])for k,v in stats.items()])
if __name__=='__main__':create()
