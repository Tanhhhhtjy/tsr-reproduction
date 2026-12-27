"""Finite identification bounds. No imputation or new rating. Metadata only."""
import os,itertools,json,collections,hashlib,time
from pathlib import Path
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
SHA=dict(supply='0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108',fresh='b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa',
         disagreement='9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26',shift='e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2',
         opportunity='9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3')
def sha(b):return hashlib.sha256(b).hexdigest()
pins={}
def get(key,tail):
    r=E/('dream-'+('pair-shift' if key=='shift' else key)+'-20261216')
    m=(r/'SHA256SUMS').read_bytes();assert sha(m)==SHA[key]
    wanted={n.removeprefix('./'):v for v,n in (row.split(maxsplit=1) for row in m.decode().splitlines())}[tail]
    source=r/tail;b=source.read_bytes()
    assert sha(b)==wanted,(key,tail);pins[str(source.relative_to(P))]=wanted
    return json.loads(b)
def dump(name,s):
    path=R/'checks'/name
    b=(json.dumps(s,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if not path.exists():
        with path.open('xb') as f:f.write(b)
    assert path.read_bytes()==b
def vote(x):
    return 'Y' if x=='YY' else 'N' if x=='NN' else '?' if x=='?' else 'U'
def fresh():
    audited=get('fresh','checks/independent-all.json');assert audited['complete'] and audited['final_n']==459
    # 'sha' and 'chars' in run/scores are for judge prose. The candidate identity is (root,key) and its length comes from slots.
    order=get('fresh','run/order.json');scores=get('fresh','run/scores.json')
    drops=set(get('fresh','checks/ballots.json')['all_risk']);roots=set(order)-drops
    votes=get('fresh','run/votes.json');walk=get('fresh','run/walk.json')['visited']
    assert len(roots)==459 and len(drops)==21
    sc={u['key']:u for u in scores if u['root'] in roots};assert len(sc)==5592
    store=collections.defaultdict(dict);seen=set()
    for r in get('fresh','run/slots.json'):
        if r['root'] not in roots or r['excluded'] is not None:continue
        tag=r['key'];item=sc[tag]
        assert tag not in seen and item['root']==r['root'] and item['key']==r['key'] and item['error'] is None and r['chars']<=2500
        seen.add(tag)
        lab=vote(''.join(votes[tag]) if tag in votes else '?')
        store[r['root'],r['arm']][tag]=(r['slot'],int(item['score']),r['chars'],lab)
    assert seen==set(sc)
    for i in sorted(roots):
        for tag in ('h','b'):
            rows=store[i,tag]
            o=order[i][tag]
            assert set(rows)==set(o['order']) and len(rows)<=7
            assert set(walk[i][tag])=={k for k in rows if k in votes}
            if rows:
                expected=min(rows,key=lambda k:(-rows[k][1],rows[k][0]))
                assert o['first']==expected and rows[expected][1]==5 and expected in votes
            if any(r[3]=='?' for r in rows.values()):assert any(r[3]=='Y' for r in rows.values())
            yield dict(panel='front_'+tag,q=sha(i.encode()),x=sorted(rows.values()),source=None)
def archive():
    slots=get('supply','rows.json')
    prior=get('shift','inputs/mapping.json')
    scans=get('disagreement','checks/intake.json')
    known=get('opportunity','private/links.json')
    assert set(known)==set(slots) and len(slots)==140 and len(prior)==139 and set(prior)<set(known)
    for i,v in sorted(prior.items()):
        meta=known[i];src=scans[i]
        assert v['q']==meta['q']==src['q'] and v['H']==meta['tags']['H']==src['hashes']['H']
        assert v['R']==meta['tags']['R']==src['hashes']['R']==src['R_locked']
        assert v['source']==src['R_source'] and v['R_length']==meta['L']['R']
        rscore=src['scores']['R'];assert int(rscore)==rscore and rscore<5
        base=(7,int(rscore),v['R_length'],vote(meta['vv']['R']))
        same={};fixed=False;answers={}
        for r in sorted(slots[i]['H'],key=lambda item:item['slot']):
            if r['reason']=='fixed_rejected':
                assert r['answer']==v['R'] and r['L']==base[2] and r['score']==rscore
                z=(r['slot'],*base[1:]);fixed=True
            elif r['reason']=='eligible':
                assert r['answer']!=v['R']
                z=(r['slot'],int(r['score']),r['L'],vote(r['votes']))
            else:continue
            assert 0<z[2]<=2500 and z[3]!='?'
            n=r['normalized'];answers[z[0]]=r['answer']
            if n not in same:same[n]=z
            else:assert same[n][1:]==z[1:]
        assert (v['source']=='Mi')==fixed
        sub=sorted(same.values());head=min(sub,key=lambda e:(-e[1],e[0]))
        assert head[1]==5 and answers[head[0]]==v['H'] and head[3]==vote(meta['vv']['H'])
        yield dict(panel='old',q=v['q'],x=sub,source=v['source'],original=base)
def edges(row):
    x=row['x'];top=max([v[1] for v in x],default=None)
    head=next((j for j,t in enumerate(x) if t[1]==top),None)
    tail=min(range(len(x)),key=lambda j:x[j][1]) if x else None
    pairs=list(itertools.permutations(range(len(x)),2))
    groups={'free':pairs,'max':[(j,k) for j,k in pairs if x[j][1]==top]}
    groups['tie']=[(j,k) for j,k in groups['max'] if x[k][1]==top]
    groups['strict']=[(j,k) for j,k in groups['max'] if x[k][1]<top]
    groups['fixed']=[(j,k) for j,k in groups['max'] if j==head]
    groups['fixed_strict']=[(j,k) for j,k in groups['strict'] if j==head]
    groups['spread']=[(j,k) for j,k in groups['fixed_strict'] if k==tail]
    groups.update({s+'_near':[(j,k) for j,k in a if abs(x[j][2]-x[k][2])<=100] for s,a in groups.items()})
    return groups,head,tail
def bounds(row):
    groups,head,tail=edges(row);x=row['x']
    grades=[z[3] for z in x];scores=[z[1] for z in x]
    output=dict(q=row['q'],panel=row['panel'],source=row['source'],k=len(x),labels=collections.Counter(grades),maximum=scores.count(5),
            first=grades[head] if x else 'empty',opportunities={k:bool(v) for k,v in groups.items()})
    output['spread_votes']=grades[head]+grades[tail] if groups['spread'] else 'NA'
    # Min/max over all joint Y/N/U completions. Edges require two distinct strings.
    idx=[k for k,r in enumerate(grades) if r=='?']
    choices={k:set() for k in [*groups,'tie_only','tie_only_near','any_good','any_bad','joint','no_good','no_bad','neither','good_no_bad','bad_no_good','good_first']}
    output['completions']=3**len(idx)
    # A bit denotes one ordered pair. There are at most 7*7 indices.
    keys={k:sum(1<<(7*a+b) for a,b in v) for k,v in groups.items()}
    for guess in itertools.product('YNU',repeat=len(idx)):
        for j,c in zip(idx,guess):grades[j]=c
        yn=0
        for j,v in enumerate(grades):
            if v=='Y':
                for k,b in enumerate(grades):
                    if b=='N':yn|=1<<(j*7+k)
        for name,bit in keys.items():choices[name].add(bool(bit&yn))
        for s in ('','_near'):choices['tie_only'+s].add(bool(keys['tie'+s]&yn) and not (keys['strict'+s]&yn))
        pos='Y' in grades;neg='N'in grades
        for name,s in [('any_good',pos),('any_bad',neg),('joint',pos and neg),('no_good',not pos),('no_bad',not neg),
                    ('neither',not pos and not neg),('good_no_bad',pos and not neg),('bad_no_good',neg and not pos),
                    ('good_first',head is not None and grades[head]=='Y')]:choices[name].add(s)
    output['lower']={k:min(v) for k,v in choices.items()};output['upper']={k:max(v) for k,v in choices.items()}
    assert choices['joint']==choices['free']
    if row['panel']=='old':
        r=row['original'];pos=x[head][3]=='Y';neg=r[3]=='N';can=output['lower']
        state=dict(keep=pos and neg,pos_only=neg and any(y=='Y' and z==5 for z,y in zip(scores,grades)),neg_only=can['fixed'] or (pos and neg),either=can['max'] or (neg and any(y=='Y' and z==5 for z,y in zip(scores,grades))))
        state['strict_neg_only']=can['fixed_strict'] or state['keep']
        state['strict_either']=can['strict'] or state['pos_only']
        output.update(r=r[3],fixed_actions=state)
        output['class']='kept' if state['keep'] else 'positive' if state['pos_only'] else 'negative' if state['neg_only'] else 'both' if state['either'] else 'none'
        assert not (state['pos_only'] and state['neg_only'] and not state['keep'])
    return output
def aggregate(rows):
    def tally(k):return {name:sum(int(x[k][name]) for x in rows) for name in rows[0][k]}
    out=dict(n=len(rows),k=sum(x['k'] for x in rows),completions=sum(x['completions'] for x in rows),
       labels=dict(sum((collections.Counter(x['labels']) for x in rows),collections.Counter())),
       possible=tally('opportunities'),lower=tally('lower'),upper=tally('upper'),
       spread_votes=collections.Counter(x['spread_votes'] for x in rows))
    if rows[0]['panel']=='old':
        out['with_original']=tally('fixed_actions');out['classes']=collections.Counter(x['class'] for x in rows)
    return out
def main():
    source=list(fresh())+list(archive());assert len(source)==1057
    rows=[bounds(v) for v in source]
    g={tag:aggregate([z for z in rows if z['panel']==tag]) for tag in ['front_h','front_b','old']}
    for s in ('Mi','M0'):g['old_'+s]=aggregate([z for z in rows if z['source']==s])
    for s,y,j in [('front_h',311,178),('front_b',290,190)]:
        assert g[s]['lower']['any_good']==g[s]['upper']['any_good']==y
        assert g[s]['lower']['good_first']==g[s]['upper']['good_first']==j
    assert g['old']['with_original']['keep']==24 and g['old']['with_original']['pos_only']==48
    dump('pool-rows.json',rows)
    out=dict(script=sha(Path(__file__).read_bytes()),pins=pins,upstream=SHA,plan=sha((P/'analysis'/R.name/'POOL_PLAN.md').read_bytes()),groups=g)
    dump('pool.json',out)
    for k,v in g.items():
        print(k,v['n'],v['k'],v['labels'],{j:(v['lower'][j],v['upper'][j]) for j in ['free','max','strict','tie','tie_only','max_near','strict_near','spread']},v.get('classes',{}),v.get('with_original',{}))
if __name__=='__main__':main()
