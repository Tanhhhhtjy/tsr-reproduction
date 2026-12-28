"""Join only sealed, individually identified TRAIN calls into the full objective.

The label side owns this reducer. The inference worker takes only (opaque key, request), never a human vote.
Temporary CPU fixtures in check_assembly use no actual model output and cannot write an admitted package.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from dataclasses import dataclass
import math,natural_cache
import fit_plan,verify_work,coordinates,templates,layout,neighbors,jobs,truth
from program import norm
class NoSupply(ValueError):
    def __init__(self,name,diagnosis):
        super().__init__(name)
        self.name=name
        self.diagnosis=diagnosis
def qcall(k):return stable('fit-greedy-from-question',k)
def bcall(k,j):return stable('fit-human-comparison',k,j)
def name_manifest(items):
    return idh([(k,s['sha'],s['seed'],s['ref_digest'])for k,s in sorted(items.items())])
def first(ui,h,p):
    assert not set(h)&set(p)
    objects={};lookup={}
    for k,z in {**h,**p}.items():
        name=qcall(k);q=z['question']
        item=jobs.render(*ui.question(q))
        assert len(item['ids'])+256<=4096
        coordinates.check_blind(ui,item,q,0,k)
        objects[name]=item;lookup[k]=name
    assert len(objects)==len(lookup)==len(set(t['sha']for t in objects.values()))
    return objects
def require_batch(data,requests,cap,seeded=False):
    assert set(data)==set(requests)
    for k,item in requests.items():
        r=data[k];ids=r['ids']
        assert type(ids)==list and 0<len(ids)<=cap and r['cap']==cap
        assert r['layout']==item['sha']==layout.signature(item['ids'],item['mask'])
        assert all(type(t)==int and 0<=t<152064 for t in ids)
        assert item['ref_digest']==r['ref_digest'] and r['seed']==item['seed']
        assert (r['seed']is not None)==seeded and r['temperature']==int(seeded)
        assert not (set(ids[:-1])&set(END))
        assert (r['stop']=='EOS' and ids[-1]in END)or(r['stop']=='CAP' and len(ids)==cap and ids[-1]not in END)
def second(ui,h,qoutputs):
    out={};report=Counter()
    for k,z in h.items():
        ref=layout.terminal(ui,qoutputs[qcall(k)]['ids'])
        assert ref['ids']==coordinates.independently_extract(ui,qoutputs[qcall(k)]['ids'])
        if not templates.natural_focus(ref):
            report['not_natural_focus']+=1
            continue
        for j,(_,task) in enumerate(jobs.paired(ui,k,'human',B,z['question'],z['candidates'],ref['ids'])):
            assert task['ref_digest']==idh(ref['ids'])and len(task['ids'])+224<=4096
            out[bcall(k,j)]=task
        report['native_focus']+=1
    return out,report
def label_join(ui,human,p,dialogues,raw_first,raw_b,raw_near):
    first_inputs=first(ui,human,p)
    require_batch(raw_first,first_inputs,256)
    b_inputs,routes=second(ui,human,raw_first)
    require_batch(raw_b,b_inputs,224)
    near_inputs,_=neighbors.sampler_inputs(ui,p)
    require_batch(raw_near,near_inputs,neighbors.LIMIT,True)
    near,supply=neighbors.derive(ui,p,raw_near)
    # This operation never uses model ranking correctness as a selector, and never
    # transforms an incorrect first response to a synthetic corrected work trace.
    verified={};proof={};fail=Counter();hr={};bt={};tags={}
    for k,r in p.items():
        ids=raw_first[qcall(k)]['ids']
        text=ui.decode(eosfree(ids))
        b=layout.terminal(ui,ids)
        a=verify_work.verify_trace(ui,r['question'],ids)
        proof[k]=dict(check=a,source=r['source'],family=r['family'],view=r['variant'],
           marker=b['kind'],correct=bool(b['kind']=='Reference' and b['value']==r['gold']),sha=idh(ids))
        if a=='ok':
            assert b['kind']=='Reference'and b['value']==r['gold']
            verified[k]=templates.sequence(first_inputs[qcall(k)],ids)
        # All candidates, including unverified first steps, have a valid objective truth.
    templates_cpu=check_frozen(HROOT/'claim-teachers.json',read(CHECK/'proof-grammar.json')['exact_prefix_tokens'])
    for k,r in {**p,**near}.items():
        row=templates.program_template(ui,k,r,k in near)
        if k in p:
            assert [a['body']for a in row['orders']]==templates_cpu[k]['orders']
            assert [a['sha']for a in row['orders']]==templates_cpu[k]['input_hashes']
        else:
            assert all(ui.decode(eosfree(raw_near[trace]['ids']))==r['candidates'][j]for j,trace in enumerate(r['response_keys']))
        bt[k]=row
    for k,r in human.items():
        seq=raw_first[qcall(k)]['ids'];ref=layout.terminal(ui,seq)
        if bcall(k,0) not in b_inputs:
            tags[k]='focus';fail['focus']+=1;continue
        a,b=[bcall(k,j)for j in (0,1)]
        target,reason=natural_cache.signed_human(ui,k,r,first_inputs[qcall(k)],[b_inputs[a],b_inputs[b]],seq,ref,[raw_b[a],raw_b[b]])
        tags[k]=reason
        if target is None:
            fail[reason]+=1;continue
        assert all(ref['ids']==u['ids'][u['slots'][0][0]:u['slots'][0][0]+u['slots'][0][1]]for u in (b_inputs[a],b_inputs[b]))
        assert target['winner']==r['winner']
        hr[k]=target
    overview=dict(routes=routes,naturals=Counter(tags.values()),humans=Counter(human[k]['corpus']for k in hr),
       integral_open_filled=len(hr)==len(human)==1536,necessary_length_balance=Counter('/'.join(map(str,bucket(human[k])))for k in hr),
       verified=len(verified),retained_program_bt=len(p),retained_standard_prefixes=2*len(p),
       retained_front_back=sum(v['style'].startswith('dual_')for v in p.values()),first_step_ce_per_family=Counter(p[k]['family']for k in verified),
       solve_reasons=Counter(z['check']for z in proof.values()),near={k:v for k,v in supply.items()if k!='per_view'},
       deficits=fail,all_human_admitted=not fail,no_relabel=True,first_failed_but_program_supervised=len(p)-len(verified))
    if not supply['pass_supply']:raise NoSupply('NEIGHBOR_SUPPLY',overview)
    if len(hr)!=1536 or fail:raise NoSupply('NATURAL_OPEN_BINDINGS',overview)
    if not verified:raise NoSupply('NO_VALIDATED_SOLVE',overview)
    steps,monitor=fit_plan.assign(human,p,near,verified,dialogues)
    signed=read(CHECK/'schedule.json')
    control=check_frozen(HROOT/'static-steps.json',signed['static_plan'])
    assert monitor==check_frozen(HROOT/'monitor.json',signed['monitor'])
    assert all({k:t[k]for k in control[str(t['i'])]}==control[str(t['i'])]for t in steps)
    overview['counts']=fit_plan.verify_schedule(steps,human,p,near,verified,dialogues)
    anchors={i:templates.dialogue(x) for i,x in dialogues.items()}
    payload=dict(steps=steps,program=bt,people=hr,anchors=anchors,solves=verified)
    return payload,overview,dict(near=near,work_candidates=proof,human_mask=tags,neighbor_trace=supply)

def make_artifacts(receipts,auth):
    # This is a CPU-only finalization, not a launcher. Only accept on-disk production receipts,
    # bound individually to the separate lease and to all three training-side input seals.
    hidden_cpu()
    assert auth['fresh_fit_lease']!=read(D/'lease-final.json')['lease']
    assert read(D/'tables/verification.json')['success'] and read(D/'tables/metrics.json')['fit_scientifically_eligible']
    assert auth['approval']==hashfile(F/'protocol.json')
    assert auth['proper_fit_boundary']and auth['raw_qwen_without_adapters']
    assert set(receipts)=={'question','compare','near'}
    for group,path in receipts.items():
        assert path.resolve().parent==F/'run/seals'
        assert hashfile(path)==auth['training_blind_receipts'][group]
    h,p,a=fit_plan.population()
    ui=layout.Interface(layout.load_tokenizer(MODEL))
    try:
        pack,stats,side=label_join(ui,h,p,a,*(read(receipts[j])for j in ('question','compare','near')))
    except NoSupply as exc:
        write(F/'run/seals/cache-admission.json',dict(status='BLOCKED',reason=exc.name,counts=exc.diagnosis))
        raise
    write(F/'run/trainer.json',pack)
    write(F/'run/private/selection.json',side)
    write(F/'run/seals/cache-admission.json',dict(status='CACHE_OK',metrics=stats,trainer=hashfile(F/'run/trainer.json'),
        manifest=hashfile(F/'run/private/selection.json'),spec=hashfile(F/'protocol.json')))
    return stats
