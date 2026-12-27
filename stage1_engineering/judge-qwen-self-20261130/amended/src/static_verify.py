import sys,gzip,json,hashlib,collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
assert sha(AP)==AM
def check(kv):
    p,v=kv;assert sha(p)==v,p
pins={R/k:v for k,v in P['bindings'].items()}
pins.update(read(E/'static.json')['asset_hashes'])
with ThreadPoolExecutor(4) as pool:list(pool.map(check,pins.items()))
ix={x['row']:x for x in read(E/'public-index.json') if x['row'] is not None}
screen={x['row']:x for x in read(F/'audit/screen.json')}
disp={x['row']:x for x in read(F/'audit/frozen-dispositions.json')}
assert len(screen)==len(ix)==290 and set(disp)=={i for i,s in screen.items() if s['categories']}
m=[];safe=[];strata=collections.Counter()
with gzip.open(R/P['data']['public']['source'],'rt') as f:
    for i,t in enumerate(f):
        if i not in ix:continue
        x=json.loads(t);frozen=ix[i];id=f'hs2-{i}'
        hashes=[h(x[k]) for k in ('prompt','response_1','response_2')]
        anno=h(json.dumps([x[k] for k in ('preference_statement','preference_elaboration','all_preferences_unprocessed','three_most_similar_preferences')],sort_keys=True,ensure_ascii=False))
        assert hashes==screen[i]['hashes']==[frozen['sha256_prompt'],*frozen['sha256_answers']] and anno==screen[i]['annotation_hash']
        if i in disp:
            d=disp[i];assert d['id']==id and d['hashes']==hashes and d['annotation_hash']==anno
            if d['disposition']=='exclude':
                m.append(dict(row=i,id=id,hashes=hashes,annotation_hash=anno,disposition='exclude',reason_category=d['reason_category']));continue
            assert d['disposition']=='retain'
        # Aggregate-only feasibility in trusted exporter; votes are never exported.
        ls=[len(x[k]) for k in ('response_1','response_2')];w=int(x['preference_strength']>0)
        strata['short' if ls[w]<ls[1-w] else 'long']+=1;strata['near']+=int(5*abs(ls[0]-ls[1])<=max(ls))
        safe.append((id,x['prompt'],[x['response_1'],x['response_2']],'open'))
assert m==read(F/'audit/exclusions.json') and {8789,8974}<={x['row'] for x in m}
assert len(safe)+len(m)==290
gates=dict(short=strata['short']>=65,near=strata['near']>=49,long=strata['long']>=146,directions=2*len(safe)>=551,ordered=len(safe)>=232)
assert all(gates.values())
anchors=[(s['id'],s['question'],s['candidates'],'closed') for s in read(O/'evidence/samples.json') if s['id'].startswith('anchor-')]
assert len(anchors)==4
for id,q,c,dom in sorted(anchors)+safe:
    for j,v in enumerate(c):put(F/'inputs'/id/f'{j}.json',dict(id=id,question=q,target=v,domain=dom))
ids=[a[0] for a in sorted(anchors)+safe]
put(F/'inputs/ids.json',ids)
layouts=read(E/'input-layouts.json')
for model in layouts:
    t=layouts[model];filtered=[z for z in t['judges'] if z['id'] in ids]
    assert len(filtered)==(2 if model=='B0' else 4)*len(ids)
    put(F/'inputs'/(model+'-layouts.json'),dict(judges=filtered,generators=t['generators']))
count=2121-6*len(m)
assert 'hs2-8677' in ids and set(ids).isdisjoint(q['id'] for q in m)
put(F/'verification/amended-static.json',dict(passed=True,source_rows=len(ix),flagged=len(disp),adjudicated=len(disp),excluded=len(m),retained=len(safe),independent_rebuild_exact=True,retained_strata=dict(strata),possible=gates,expected_sequences=count,retained_ids_sha256=sha(F/'inputs/ids.json'),dispositions_sha256=sha(F/'audit/frozen-dispositions.json'),exclusions_sha256=sha(F/'audit/exclusions.json'),screen_sha256=sha(F/'audit/screen.json'),bindings_verified=len(pins),amendment=AM,protocol=PIN))
print(len(safe),strata,count)
