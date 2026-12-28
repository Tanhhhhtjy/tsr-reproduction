"""Three disjoint strata with both counterfactual twins kept together. Training assets only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from program import *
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
def build():
    clear_devices()
    mask,z,safe=supply();safe_p={p['view']for b in mask for p in b['program']if p['safety_allowed']}
    assert len(safe_p)==1152
    old=read(VER/'data/train-sources.json');pilot=set(read(VER/'data/pilot.json'))
    assert len(old)==576 and len(pilot)==72
    d0=read(D0/'PERMANENT_EXCLUSIONS.json')
    assert hashfile(D0/'PERMANENT_EXCLUSIONS.json')=='05f4cc9baad3acc6994160201035773b400fd656cc9dbdaa024cc170a21b202b'
    roots=set(d0['ancestors']+d0['program_sources'])|pilot
    blocked=set(d0['normalized_text_sha256'])
    used=set(blocked)
    known=set().union(*(names(x)for x in old))|used
    reg={nm:[]for nm in ['witness','discard','fit']}
    tk=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    for j,nm in enumerate(reg):
        for f in OLD:
            for sty in STYLES:
                items=sorted((x for x in old if x['source']not in roots and x.get('parent_source')not in roots and x['family']==f and x['style']==sty and not used&names(x) and sum(map(lexical,x['rows']))==0),key=lambda s:order('select',nm,s['source']))
                need=[1,1,6][j];picks=[]
                for n in range(need):
                    target=(STYLES.index(sty)+OLD.index(f)+n+j)%2
                    can=[t for t in items if t not in picks]
                    ensure(can,(nm,f,sty,len(items)))
                    item=next((t for t in can if t['rows'][0]['slot']==target),can[0])
                    picks.append(item)
                    for r in item['rows']:
                        assert r['id'] in safe_p and z[r['id']]['question']==th(r['question'])and z[r['id']]['targets']==list(map(th,r['slots']))
                    assert not names(item)&used
                    roots.update([item['source'],item.get('parent_source',item['source'])])
                    used.update(names(item));reg[nm].append(item)
        for f in PROXY:
            for i in range(4*[0,1,2][j],4*[1,2,8][j]):
                for a in range(8192):
                    item=proxy(f,i,a)
                    if not item or names(item)&known or len(names(item))!=4 or any(map(lexical,item['rows'])):continue
                    if any(len({len(tk.encode(t,add_special_tokens=False).ids)for t in r['slots']})!=1 for r in item['rows']):continue
                    known.update(names(item));used.update(names(item));reg[nm].append(item);break
                else:raise RuntimeError((f,i))
    stats={};stores={}
    for nm,items in reg.items():
        stats[nm]=inspect(items,tk)
        rootdir=FIT if nm=='fit'else D
        tag='program'if nm=='fit' else nm+'-program'
        store=unpack(items);stores[nm]=store
        save(rootdir/('private/'+tag+'.json'),store)
        stats[nm].update(views_digest=idh(store),safety='Signed approved training templates and synthetic fixed natural language with numeric and registered slot leaves only.')
        save(rootdir/('checks/'+tag+'.json'),stats[nm])
    allroots={z['root']for m in stores.values()for z in m.values()}
    assert len(allroots)==384 and not allroots&set(d0['ancestors']+d0['program_sources'])
    assert len(used-blocked)==384*4
    save(D/'checks/program-splits.json',dict(d0=hashfile(D0/'PERMANENT_EXCLUSIONS.json'),reservations={k:v['views_digest']for k,v in stats.items()},
        unique_roots=len(allroots),new_normal_texts=len(used-blocked),overlap=0,previous_pilot=0,old_pool_exclusions=len(pilot)))
    print({k:(m['sources'],m['views'],m['lexical_counts'])for k,m in stats.items()})
if __name__=='__main__':build()
