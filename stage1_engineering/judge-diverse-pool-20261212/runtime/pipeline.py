"""Immutable request lists and joins. No preference labels in GPU workers."""
from paths import *
from design import obj,ROOT,SAF,prior,gen_layout
from measurement import lines,safe_layout,release
from safe_gate import safety_jobs,serialize,get_contract,packed,th,inspect_candidate
from collections import Counter
import subprocess

S=RUN/'safety'
def immutable(p,v):
    if p.exists():
        if read(p)!=v:raise RuntimeError('immutable evidence conflict: '+p.name)
    else:save(p,v)

def panel():
    qs={r['id']:r for r in lines(OUT/'inputs/questions.jsonl')}
    js=lines(OUT/'inputs/generation.jsonl')
    return qs,js

def seal(stage,tasks):
    d=RUN/'inputs';f=d/(stage+'.json')
    assert len(set(key(t) for t in tasks))==len(tasks)>0
    immutable(f,tasks)
    immutable(d/(stage+'.seal'),dict(protocol=pin(),sha256=sha(f),n=len(tasks)))
    return tasks

def generate_jobs():
    qs,js=panel();batches=[]
    for brief in (False,True):
        for k,r in qs.items():
            jobs=[j for j in js if j['group']==k and (j['slot']==5)==brief]
            _,_,ids=gen_layout(r['question'],brief)
            assert all(j['prompt_ids_sha256']==prior.tid_hash(ids) for j in jobs)
            batches.append(dict(key=obj([k,brief]),jobs=jobs,ids=ids,mask=[1]*len(ids)))
    assert len(batches)==48 and sum(len(t['jobs']) for t in batches)==144
    return seal('generation',batches)

def collect(stage):
    raw=RUN/'raw'/stage
    tasks=rows(stage)
    assert {key(t) for t in tasks}=={p.parent.name for p in raw.glob('*/receipt.json')}
    receipts={};hashes={}
    for t in tasks:
        k=key(t);p=raw/k/'receipt.json';r=read(p)
        assert r['key']==k and r['protocol']==pin() and r['task_sha256']==obj(t)
        lease=read(RUN/'leases'/(r['lease']+'.json'))
        assert lease['started_on_empty_uuid'] and lease['uuid']==r['uuid'] and lease['stage']==stage
        receipts[k]=r;hashes[k]=sha(p)
    immutable(RUN/(stage+'-index.json'),hashes)
    return receipts

def join_generation():
    receipts=collect('generation');gs={}
    for t in rows('generation'):
        r=receipts[key(t)]['generated']
        assert set(r)=={j['key'] for j in t['jobs']}
        for j in t['jobs']:
            x=r[j['key']];ids=x['output_ids'];end=ids[-1] in (151643,151645)
            assert x['job_sha256']==obj(j) and x['seed']==j['seed'] and x['temperature']==j['temperature']
            assert x['text_sha256']==th(x['text']) and 1<=len(ids)<=768 and (end or len(ids)==768)
            assert x['text']==prior.tokenizer().decode(ids[:-1] if end else ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
        gs.update(r)
    assert len(gs)==144
    immutable(S/'generated.json',gs)
    immutable(RUN/'generation.json',dict(candidates=len(gs),tokens=sum(len(r['output_ids']) for r in gs.values()),stop=dict(Counter(r['stop'] for r in gs.values())),digest=sha(S/'generated.json')))
    return gs

def scalar_jobs():
    qs,js=panel();gs=read(S/'generated.json');unique={};contract=get_contract()
    for j in js:
        case=dict(question=qs[j['group']]['question'],targets=[gs[j['key']]['text']])
        for field,k,q,t in safety_jobs(case):
            ids=serialize(contract,prior.tokenizer(),field[0],q,t)
            row=dict(id=k,mode=field[0],ids=ids,input_hash=th(packed(ids).decode()))
            if k in unique:assert unique[k]==row
            unique[k]=row
    queue=sorted(unique.values(),key=lambda r:(len(r['ids']),r['id']))
    batches=[]
    while queue:
        n=min(8,len(queue))
        while n>1 and n*len(queue[n-1]['ids'])>8192:n-=1
        batch=queue[:n];del queue[:n]
        batches.append(dict(key=obj([r['id'] for r in batch]),batch=batch,screen_sha=sha(SAF/'screen-protocol.json')))
    return seal('scalar',batches)

def join_scalar():
    res=collect('scalar');qs,js=panel();gs=read(S/'generated.json');z={}
    for task in rows('scalar'):
        rs=res[task['key']]['rows']
        assert rs.keys()=={i['id'] for i in task['batch']}
        z.update(rs)
    scr={}
    for j in js:
        qr=qs[j['group']];k=j['key']
        scr[k]=inspect_candidate(qr['parent_unit'],qr['question'],gs[k]['text'],z)
    immutable(S/'scalar-rows.json',z);immutable(S/'screens.json',scr)
    counts={}
    for name in ['topic','refusal','history','risk']:
        entries={k:v[name] for k,v in scr.items() if v[name]}
        immutable(S/(name+'.json'),entries);counts[name]=len(entries)
    counts['union']=sum(any(x[n] for n in ('topic','refusal','history','risk')) for x in scr.values())
    immutable(RUN/'scalar.json',dict(jobs=len(z),counts=counts,census=len(scr),screen_hash=sha(S/'screens.json')))

def publish():
    names=('generated.json','scalar-rows.json','safety-votes.json')
    manifest=S/'manifest.json';immutable(manifest,{n:sha(S/n) for n in names})
    if not (OUT/'release').exists():
        subprocess.run([str(PY),'-B',str(OUT/'src/materialize.py'),'--accepted-protocol-sha256',pin(),'--evidence',str(S),'--evidence-manifest-sha256',sha(manifest)],check=True)
    ver=read(OUT/'release/release-verification.json')
    assert ver['parent_inputs']==sha(manifest) and ver['protocol']==pin()
    assert all(sha(OUT/'release'/p)==h for p,h in ver['pins'].items())
    layouts,packets,maps,screens,keep=release(*(read(S/f) for f in names))
    assert obj(layouts)==obj(lines(OUT/'release/comparison-layouts.jsonl'))
    for s in 'ab':
        assert packets[s]==lines(OUT/f'release/packets/reviewer-{s}.jsonl')
        assert maps[s]==read(OUT/f'release/private/map-{s}.json')
    immutable(RUN/'allowed.json',keep)
    immutable(RUN/'safety-summary.json',dict(**read(RUN/'scalar.json'),**read(S/'alignment.json'),eligible=len(keep),removed=sorted(set(screens)-set(keep)),comparison_orders=len(layouts),blind_pairs=len(maps['a']),manifest=sha(manifest)))
    qs,js=panel();index={e['pair_id']:e for e in lines(OUT/'inputs/pairs.jsonl')};tasks=[]
    for l in layouts:
        gid=index[l['pair_id']]['group']
        ids,mask,pos,_=safe_layout(qs[gid]['question'],keep[l['a']],keep[l['b']])
        assert l['binding']==[prior.tid_hash(x) for x in (ids,mask,pos)]
        tasks.append(dict(key=l['request_id'],layout=l,ids=ids,mask=mask,pos=pos))
    return seal('comparison',tasks)

