"""Training-only exact and near component fence. Inputs outside training restricted to prior hashes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from human import BLOCKED
import struct, tempfile, collections, itertools
def registry():
    v=check_frozen(SC/'protocol-revised-v2.json','8194faa8310483a4a5908efafa91cf063019d7909a399bebaaaddef1e2ffbeaa')
    raw=check_frozen(SC/'private/inventory.json',v['required_artifacts']['private/inventory.json'])
    exc=check_frozen(SC/'exclusions.json',v['required_artifacts']['exclusions.json'])
    assert all(set(x)=={'cohort','question','targets','keys'} for x in raw.values())
    blocked=set(BLOCKED);all_h2=set()
    for k,u in raw.items():
        s={u['question'],*u['targets']}
        assert all(len(v)==64 for v in s)
        if u['cohort']=='human':all_h2.update(s)
        if k in exc['excluded_units']or u['cohort']not in ('human','program'):blocked.update(s)
    return blocked,all_h2
def gram(t):
    return {t[i:i+5]for i in range(max(1,len(t)-4))}
def related(x,y):
    a,b=gram(x),gram(y)
    return 5*len(a&b)>=4*len(a|b)
def near(docs,active):
    n=len(docs);assert len(active)==n
    code=HS3/'src/near.cpp'
    assert hashfile(code)=='7e6de63d2b76d493ee89e7ae2ce852acd4e557ad007fe38cbe48b0de91f2abda'
    with tempfile.TemporaryDirectory(dir=HROOT)as scratch:
        src=Path(scratch)/'normalized.bin';out=Path(scratch)/'intersections'
        with src.open('wb')as h:
            for s,v in zip(docs,active):
                t=s.encode();h.write(struct.pack('<BI',int(v),len(t))+t)
        binary=HROOT/'near'
        assert hashfile(binary)==read(CHECK/'near-build.json')['binary']
        p=subprocess.run([str(binary),str(src),str(out)],capture_output=True,text=True,check=True)
        rows=[list(map(int,z.split()))for z in out.read_text().splitlines()]
        for i,j,shared,total in rows:
            assert active[i]or active[j]
            a,b=gram(docs[i]),gram(docs[j])
            assert i!=j and shared==len(a&b) and total==len(a|b) and 5*shared>=4*total
        return rows,p.stderr.strip()
def build():
    hidden_cpu()
    pre=read(CHECK/'screen.json')
    candidates=check_frozen(HROOT/'screened.json',read(CHECK/'hs2-recheck.json')['screen'])
    bank=check_frozen(PRIV/'human-bank.json',pre['original_HS2'])
    blocked,h2=registry()
    assert len(blocked)>1000
    old=read(D0/'PERMANENT_EXCLUSIONS.json')
    assert not set(old['open_positions']) & set(bank)
    comp=set(k for k,r in candidates.items()if (set(r['target_hashes']+[r['question_sha']]) & (blocked | (h2 if r['corpus']=='HS3'else set()))))
    protected='BLOCK'
    docs=defaultdict(set)
    def add(k,row):
        for phrase in userq(row['question'])+[norm(z)for z in row.get('candidates',[])]:
            if phrase:docs[phrase].add(k)
    def many(file):
        for row in read(file).values():add(protected,row)
    for f in [D0/'private/human.json',D0/'private/program.json',PRIV/'discard-human.json',PRIV/'discard-program.json',
              PRIV/'witness-human.json',PRIV/'witness-program.json',HROOT/'program.json']:
        many(f)
    h2_active={r['position']for k,r in candidates.items() if r['corpus']=='HS2'}
    for k,x in bank.items():
        if k not in h2_active:add(protected,x)
    for k,x in candidates.items():add(k,x)
    names=sorted(docs,key=th);holders=[docs[x]for x in names]
    parent={k:k for k in [protected,*candidates]}
    def root(k):
        while k!=parent[k]:
            parent[k]=parent[parent[k]];k=parent[k]
        return k
    def join(items):
        a,*rem=sorted(items)
        for b in rem:
            x,y=sorted([root(a),root(b)])
            if x!=y:parent[y]=x
    for h in holders:
        if len(h)>1:join(h)
    literal_edges=sum(len(h)>1 for h in holders)
    active=[s!={protected}for s in holders]
    links,stats=near(names,active)
    for i,j,*_ in links:join(holders[i]|holders[j])
    # A single cross-split connection fences the entire connected component.
    for k in comp:join([k,protected])
    by=defaultdict(list)
    for k in sorted(candidates):by[root(k)].append(k)
    ban=set(by.pop(root(protected),[]))
    # Keep at most one per component by a deterministic key, irrespective of label or score.
    kept={};drop=[]
    for k,g in by.items():
        one=min(g,key=lambda c:stable('component',c))
        kept[one]=k;drop.extend(x for x in g if x!=one)
    assert len(kept)+len(drop)+len(ban)==len(candidates)
    assert not set(kept)&(set(drop)|ban)
    survivors={k:candidates[k] for k in kept}
    files=HROOT/'component-split.json'
    write(files,dict(kept=kept,blocked=sorted(ban),redundant=sorted(drop),
        direct_hash_hits=sorted(comp),links=[[th(names[i]),th(names[j]),l,r]for i,j,l,r in links]))
    inp=HROOT/'review-frame.json'
    write(inp,survivors)
    rec=dict(created=utc(),implementation=hashfile(Path(__file__)),source=read(CHECK/'hs2-recheck.json')['screen'],raw_hs3=pre['upstream_hs3']['sha256'],
      prior_hashes_only=hashfile(SC/'private/inventory.json'),registry_hash_count=len(blocked),input_n=len(candidates),
      hash_hits=len(comp),reserved_component_n=len(ban),secondary_in_component=len(drop),identical_shared_text_n=literal_edges,
      exact_5gram_overlaps=len(links),cpp=stats,docs=len(docs),active=sum(active),threshold='.80 inclusive, normalized Unicode 5-gram Jaccard',
      review_n=len(survivors),components=hashfile(files),checked_fields=['full question','root and every user turn','two answers and swaps'],
      counts=Counter('/'.join(map(str,bucket(r)))for r in survivors.values()),review_frame=hashfile(inp))
    save(CHECK/'dedup.json',rec)
    print(compact(rec))
if __name__=='__main__':build()
