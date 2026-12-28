"""Independent pre/post split audit on approved training inputs and hash-only panel registries."""
from pathlib import Path
import sys,unicodedata,re
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
def norm(text):
    a=unicodedata.normalize('NFKC',text).casefold().split()
    return sha(' '.join(a).encode('utf-8'))
def texts(row):
    return [row['question'],*row['candidates']]
def run():
    clear_devices();verify_pin()
    denied=read(D/'PERMANENT_EXCLUSIONS.json')
    groups=['witness-program','discard-program','witness-human','discard-human','dialogue-rows']
    maps=[read(PRIV/(n+'.json'))for n in groups]
    old=read(D0/'PERMANENT_EXCLUSIONS.json');d1=read(D1/'PERMANENT_EXCLUSIONS.json')
    assert [len(z)for z in maps]==[96,96,16,48,24]
    pool=set();raw=set();sources=set();hs=set();prompt=set()
    audit={}
    for n,r in zip(groups,maps):
        normed={norm(x)for t in r.values() for x in texts(t)}
        raw.update(th(x)for t in r.values()for x in texts(t))
        prompt.update(th(t['question'])for t in r.values())
        assert not pool&normed
        pool.update(normed)
        if 'program'in n:
            pairs=defaultdict(list)
            for t in r.values():
                pairs[t['root']].append(t)
            assert len(pairs)==48 and not set(pairs)&sources
            sources.update(pairs)
            for a,b in pairs.values():
                assert a['candidates']==b['candidates']and a['claims']==b['claims']
                assert a['gold']!=b['gold'] and a['winner']^b['winner']==1
                for c in [a,b]:assert c['claims'][c['winner']]==c['gold']
            assert len(normed)==192
        else:
            assert len(normed)==3*len(r)
            hs.update(t['position']for t in r.values())
        audit[n]=dict(n=len(r),unique=len(normed),sha=hashfile(PRIV/(n+'.json')))
    assert pool==set(denied['normalized_text_sha256']) and len(pool)==648
    assert hs==set(denied['human_positions']) and len(hs)==88
    assert sources==set(denied['program_roots']) and len(sources)==96
    assert len(prompt)==280 and prompt==set(denied['exact_questions'])
    prior={k:set(t['normalized_text_sha256'])for k,t in [('D0',old),('D1',d1)]}
    for name in ('people','program'):
        group=read(FIT/('private/'+name+'.json'))
        prior['Fit-'+name]={norm(x)for row in group.values() for x in texts(row)}
        assert set(read(FIT/'private/monitor.json')['human'if name=='people'else name])<=group.keys()
    a=ROOT/'engineering/judge-pairwise-probe-20261209/pair-index.jsonl'
    b=ROOT/'engineering/judge-diverse-pool-20261212/resumed/release/comparison-layouts.jsonl'
    docs=read(D/'checks/program.json')
    for f,sig in docs['fences'].items():assert hashfile(ROOT/f)==sig
    registered=set()
    for f in (a,b):
        for x in map(json.loads,f.read_bytes().splitlines()):
            registered.update(x['texts']if f==b else [x['question_sha256'],*x['candidate_sha256']])
    assert len(registered)==docs['panel_digests'] and not raw&registered
    hits={k:len(v&pool)for k,v in prior.items()};assert not any(hits.values())
    mask=read(SC/'schedule-mask.json')
    assert hashfile(SC/'schedule-mask.json')==read(D/'checks/people.json')['prior_safety']
    signed={f"{t['position']:04d}":t['winner_slot'] for v in mask for t in v['human']if t['safety_allowed']}
    assert hs<=signed.keys()
    for d in maps[2:]:
        for t in d.values():
            assert signed[t['position']]==t['winner']
            assert t['target_hashes']==list(map(th,t['candidates']))
    summary=dict(passed=True,groups=audit,overlap_normalized=hits,protected_digest_count=len(registered),exact_protected_hits=0,
         prior_safety_allowed_hs2=len(hs),n_questions=len(prompt),distinct_program_roots=len(sources),twin_response_identity=True,
         distinct_normalized_texts=len(pool),permanent=hashfile(D/'PERMANENT_EXCLUSIONS.json'),code=hashfile(Path(__file__)))
    if '--record'in sys.argv:write(D/'analysis/split-check.json',summary)
    assert read(D/'analysis/split-check.json')==summary
    print(compact({k:v for k,v in summary.items()if k!='groups'}))
if __name__=='__main__':run()
