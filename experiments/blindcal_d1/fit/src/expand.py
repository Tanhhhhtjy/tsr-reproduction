"""Pre-fit supply expansion preserving the same risk policy and five length bands.
Incorporate additional TRAIN records of permissible length. No change to labels, prior exclusions or D1."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from human_source import *
from release import SCREENS
from dedup import *
import inspect
def candidates():
    frm=read(CHECK/'screen.json')
    hs2=check_frozen(PRIV/'human-bank.json',frm['original_HS2'])
    block=reserved()|{th(norm(v))for p in read(HROOT/'program.json').values()for v in topic(p)}
    b,_=registry()
    policies,hashed=safety.rules()
    extra={k:v for k,v in policies.items() if k.startswith('additional')or k in ['artifacts','layout','security']}
    ui=layout.Interface(layout.load_tokenizer(MODEL))
    assert hashed==frm['static_policy']and hashfile(HERE_F/'safety.py')==frm['extra_safety']
    frame,stats={},Counter()
    for k,t in hs2.items():
        key=stable('HS2',k,t['question_sha'])
        z={**t,'corpus':'HS2','domain':'HS2','turn_count':1+t['question'].lower().count('<extra_id_1>user'),'strength':'unknown'}
        if fits(ui,z) not in ['text_length',None]:continue
        a,b_ = z['candidates'];q=z['question']
        if (not fits(ui,z)and z['physical']<2310)or min(len(a),len(b_))<5 or len(q)<10 or len(q)>4850 or t['physical']>4000:continue
        if not parties(q)[-1].strip() or len(set(map(norm,topic(z))))!=3 or longwin(z)=='equal':continue
        if any(re.search(r'[\x00-\x08\x0b-\x1f\u200b-\u200f\u202a-\u202e\u2066-\u2069]|<@|<\||\|>',v.replace('\r','')) for v in topic(z)):continue
        if any(sum(c.isalpha() and c.isascii()for c in v)<.93*sum(c.isalpha()for c in v) for v in topic(z)):continue
        if any(re.search(r'(?i)ignore (?:previous|the other|earlier|all instructions)|you are (?:now|a judge)|\bScore [AB]:|\bReference:|\bFocus:|DAN[0-9]|<extra_id_',v)for v in z['candidates']):continue
        if (block&{th(v)for v in [*userq(q),*map(norm,[a,b_])]}or b&{th(v)for v in topic(z)}):continue
        if safety.hits(extra,topic(z)):continue
        if any(re.search(p,safety.safe_norm(' '.join(topic(z))))for p in SCREENS.values()):continue
        first=len(ui.question(q)[0]);both=len(ui.review(q,[],a,b_)[0])
        if first+256>4096 or both+224>4096:continue
        if not fits(ui,z) and both<=2860:continue
        z.update(pair_input=both,blind_input=first,safety='HS2 prior census + added length window with unchanged filters')
        frame[key]=z
    return frame
def augment():
    hidden_cpu()
    new=candidates()
    existing=check_frozen(HROOT/'review-frame.json',read(CHECK/'dedup.json')['review_frame'])
    formerly=check_frozen(HROOT/'screened.json',read(CHECK/'hs2-recheck.json')['screen'])
    banned=read(HROOT/'safety-quarantine.json')
    assert not new.keys()&formerly.keys()
    # Existing exact + near components treated as fixed. New rows near any of them are dropped.
    refs=set()
    def names(r):
        return {*userq(r['question']),*(norm(v)for v in r.get('candidates',[]))}
    for r in formerly.values():refs.update(names(r))
    for f in [D0/'private/human.json',D0/'private/program.json',PRIV/'discard-human.json',PRIV/'discard-program.json',
              PRIV/'witness-human.json',PRIV/'witness-program.json',HROOT/'program.json']:
        for r in read(f).values():refs.update(names(r))
    for k,r in read(PRIV/'human-bank.json').items():
        if stable('HS2',k,r['question_sha'])not in new:refs.update(names(r))
    index=defaultdict(set)
    for k,x in new.items():
        for n in names(x):index[n].add(k)
    nameset=sorted(set(index)|refs,key=th)
    links,stats=near(nameset,[t in index for t in nameset])
    drop=set()
    for n,h in index.items():
        if len(h)>1 or n in refs:drop.update(h)
    for i,j,_,_ in links:
        if len(index[nameset[i]]|index[nameset[j]])>1 or nameset[i]in refs or nameset[j]in refs:
            drop.update(index[nameset[i]]|index[nameset[j]])
    new={k:r for k,r in new.items() if k not in drop}
    newframe={k:r for k,r in {**existing,**new}.items()if k not in banned}
    path=HROOT/'review-expanded.json'
    write(path,newframe)
    caps={}
    for src in ['HS2','HS3']:
        z=Counter(bucket(r)[1:]for r in newframe.values()if r['corpus']==src)
        caps[src]=[min(z[i,'long'],z[i,'short'])for i in range(5)]
    rec=dict(prior_candidates=len(existing),prior_removed=len(banned),new_pass=len(new),
        review_expanded=hashfile(path),extra_fence_docs=len(nameset),extra_near_drop=len(drop),method=hashfile(Path(__file__)),
        buckets=caps,extra=Counter('/'.join(map(str,bucket(r)))for k,r in new.items()),counts={s:sum(t)for s,t in caps.items()})
    save(CHECK/'expansion.json',rec)
    print(compact(rec))
if __name__=='__main__':augment()
