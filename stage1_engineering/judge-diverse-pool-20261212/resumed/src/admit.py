"""Take an exact induced subgraph of the precommitted draw. Never regenerate or refill."""
from paths import *
from pipeline import panel, immutable, seal, lines, S
from design import obj,prior,jobid,distinguish,resolution
from safe_gate import authorized_texts
from measurement import safe_layout
from collections import Counter
import shutil
BASE='d8ab706b4ead4c72a4907f365700451f740cf9c3644d2525257a18da1353a30c'

def bounds(n,b):
    return dict(pairs=n,blind=b,min_wide=(n+4)//5,max_flips=n//2,min_same=(3*b+4)//5,
                low_same_max=46*b//120,tie_votes_trigger_min=b+1,
                min_consensus=15,min_strict_agreement=.8,low_agreement_strict_below=.65,
                max_flip_fraction_within_wide=.2,min_consensus_match=.6)

def inputs():
    assert sha(OUT/'protocol-draft.json')==BASE
    assert all(sha(OUT.parents[1]/f)==h for f,h in read(OUT/'protocol-draft.json')['pins'].items())
    assert all(sha(OUT/f)==h for f,h in read(PARENT/'evidence-index.json')['pins'].items())
    for phase in ('generation','scalar'):
        for key,digest in read(PARENT/(phase+'-index.json')).items():
            assert sha(PARENT/'raw'/phase/key/'receipt.json')==digest
    assert all(sha(S/name)==h for name,h in read(S/'manifest.json').items())
    qs,js=panel()
    gs=read(S/'generated.json')
    keep,screens=authorized_texts(qs,js,gs,read(S/'scalar-rows.json'),read(S/'safety-votes.json'))
    assert len(keep)==144 and all(v['disposition']=='KEEP' for v in screens.values())
    removed={k for k,g in gs.items() if 151644 in g['output_ids']}
    assert removed=={k for k,t in keep.items() if '<|im_start|>' in t}=={r['key'] for r in read(PARENT/'layout-stop.json')['affected']}
    assert len(removed)==12
    survivors={k:t for k,t in keep.items() if k not in removed}
    assert len(survivors)==132
    assert all(t==gs[k]['text'] for k,t in survivors.items())
    return qs,js,gs,removed,survivors

def freeze():
    qs,js,gs,removed,keep=inputs()
    edges=lines(OUT/'inputs/pairs.jsonl')
    orders=lines(OUT/'inputs/comparisons.jsonl')
    ok={e['pair_id'] for e in edges if all(jobid(e['group'],s) in keep for s in e['slots'])}
    drop={e['pair_id'] for e in edges}-ok
    assert drop==set(read(PARENT/'layout-stop.json')['pair_ids_by_subset']['all'])
    kept=[r for r in orders if not ({r['a'],r['b']}&removed)]
    assert len(kept)==602 and Counter(r['pair_id'] for r in kept)==Counter({p:2 for p in ok})
    limits={}
    for subset in ['default_only','all','brief_related']:
        initial=[r for r in edges if subset=='all' or r['subset']==subset]
        retained=[r for r in initial if r['pair_id'] in ok]
        limits[subset]={k:bounds(len(es),sum(e['blind'] for e in es)) for k,es in [('original',initial),('retained',retained)]}
    counts=Counter(j['source'] for j in js if j['key'] in keep)
    assert counts==dict(zip(['default_0.7','default_1.0','default_1.3','default_1.5','brief_0.7'],[24,48,23,13,24]))
    pins=[PARENT/n for n in ['summary.json','independent.json','layout-stop.json','generation-index.json','scalar-index.json','evidence-index.json','resource-ledger.json','weights.json','safety/manifest.json','safety/generated.json','safety/safety-votes.json','safety/scalar-rows.json']]
    acc=OUT.parents[1]/'analysis/judge-diverse-pool-20261212/ACCEPTANCE.md'
    amend=dict(base_protocol=BASE,accepted_by='main and explicit user instruction',acceptance_sha256=sha(acc),status='FROZEN',
        revision='Remove only the 12 original bodies emitting native Qwen im_start ID 151644. Safety KEEP stays recorded separately. No new generations of candidates, escaping, substitution, deletion from parent archive, safety revote, or redrawing.',
        removed_keys=sorted(removed),retained_candidate_text_sha256={k:gs[k]['text_sha256'] for k in keep},remaining_sources=counts,
        removed_pairs=sorted(drop),removed_blind_pairs=sorted(e['pair_id'] for e in edges if e['blind'] and e['pair_id'] in drop),
        ordered_comparisons_sha256=obj(kept),planned_comparisons=602,retained_pairs=301,remaining_blind=103,
        thresholds=limits,interpretation='Use the original exact proportional tests on the retained graph and induced blind sample. Fixed consensus minimum 15. Full, default-only and brief-related all reported, default-only read first. Report original integer thresholds in parallel. Attrition especially at T=1.5 limits generalization.',
        route='Only original diagnostics and reporting; no fit, HH400, TSR or external research API.',source_hashes={str(p.relative_to(OUT)):sha(p) for p in pins})
    immutable(RUN/'supplement.json',amend)
    if not (RUN/'freeze.json').exists():
        save(RUN/'freeze.json',dict(base_protocol=BASE,supplement_sha256=sha(RUN/'supplement.json'),utc=utc(),code=sha(Path(__file__))))
    print(pin(),counts,limits,flush=True)
    return amend,qs,js,keep,kept

def release():
    amend,qs,js,keep,orders=freeze()
    dest=RUN/'release';immutable(RUN/'allowed.json',keep)
    assert not any('<|' in v for v in keep.values())
    for s in 'ab':
        m=read(OUT/f'private/map-{s}.json')
        assert len(m)==120 and len(set(r['blind_id'] for r in m))==120
        m=[r for r in m if r['pair_id'] not in amend['removed_pairs']]
        assert len(m)==103
        immutable(dest/f'private/map-{s}.json',m)
    idx={r['key']:r for r in js};edges={e['pair_id']:e for e in lines(OUT/'inputs/pairs.jsonl')}
    layouts=[];tasks=[];starts={}
    for r in orders:
        p=r['pair_id'];a=r['a'];b=r['b'];g=edges[p]['group']
        assert idx[a]['group']==idx[b]['group']==g and r['original_question_sha256']==qs[g]['question_sha256']
        assert [idx[k]['slot'] for k in (a,b)]==(edges[p]['slots'] if r['order']=='AB' else edges[p]['slots'][::-1])
        ids,mask,pos,spans=safe_layout(qs[g]['question'],keep[a],keep[b])
        skeleton=(len(ids),[(s,w) for s,_,w in spans])
        assert starts.setdefault(p,skeleton)==skeleton
        assert pos==list(range(len(ids))) and len(ids)+224<=4096 and len(ids)==len(mask)
        for i,(s,n,w) in enumerate(spans):
            assert mask[s:s+w]==[1]*n+[0]*(w-n)
            if i:
                t=keep[(a,b)[i-1]]
                assert prior.tokenizer().decode(ids[s:s+n],clean_up_tokenization_spaces=False)==json.dumps(t,ensure_ascii=False)
        layout=dict(pair_id=p,request_id=r['request_id'],order=r['order'],a=a,b=b,spans=spans,n=len(ids),binding=[prior.tid_hash(x) for x in (ids,mask,pos)],texts=[amend['retained_candidate_text_sha256'][k] for k in (a,b)])
        layouts.append(layout);tasks.append(dict(key=r['request_id'],layout=layout,ids=ids,mask=mask,pos=pos))
    def write(f,records):
        body=''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in records)
        if f.exists():assert f.read_text()==body
        else:f.write_text(body)
    write(dest/'comparison-layouts.jsonl',layouts)
    for s in 'ab':
        mapping=read(dest/f'private/map-{s}.json');packet=[]
        for m in mapping:
            e=edges[m['pair_id']];g=e['group'];i,j=e['slots']
            assert e['blind']
            if m['visible_A_is_canonical_B']:i,j=j,i
            packet.append(dict(blind_id=m['blind_id'],question=qs[g]['question'],response_a=keep[jobid(g,i)],response_b=keep[jobid(g,j)]))
        write(dest/f'packets/reviewer-{s}.jsonl',packet)
    shutil.copyfile(OUT/'packets/READ_ME.md',dest/'packets/READ_ME.md')
    seal('comparison',tasks)
    for name,counts in amend['thresholds'].items():
        z=counts['retained'];n=z['pairs'];b=z['blind']
        assert distinguish(z['min_same'],0,0,b)=='majority_distinguishable'
        assert distinguish(z['min_same']-1,0,0,b)!='majority_distinguishable'
        assert distinguish(z['low_same_max'],0,0,b)=='majority_indistinguishable'
        assert resolution(z['min_wide'],z['min_wide']//5,n//2,n,9,15)=='yes'
        assert resolution(z['min_wide']-1,0,0,n,9,15)=='no'
        assert resolution(z['min_wide'],0,n//2+1,n,9,15)=='no'
    immutable(RUN/'admission.json',dict(protocol=pin(),all_survivors_byte_identical=True,eligible=132,original_keep=144,orders=len(tasks),blind=103,
        physical_max_with_reserve=max(l['n'] for l in layouts)+224,layout_complete=True,paired_layout_keys=len(starts),threshold_boundaries=True,
        files={str(p.relative_to(RUN)):sha(p) for p in dest.rglob('*') if p.is_file()}))
if __name__=='__main__':
    os.umask(0o077)
    release()
