"""Offline receipt audit. Run with /mnt/ultrarag_env/bin/python -IB verify.py."""
import hashlib
import json
import os
import random
import re
import statistics as stats
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
STUDY = HERE.parent
SOUP = STUDY/'phase3'
B1 = STUDY.parent/'judge-b1-20261123'
FORMAL = B1/'formal'
sys.path[:0] = [str(HERE), str(FORMAL/'src')]
os.environ.update(HF_HUB_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1', CUDA_VISIBLE_DEVICES='',
                  TOKENIZERS_PARALLELISM='false')
import pyarrow.parquet as pq
from transformers import AutoTokenizer
import retention_scores as official
from runtime import messages
from adjudications import FINAL_CLAIMS, GAINS, LOSSES

ARMS = ('B0', 'PL')
TYPES = ('both_wrong','repair','damage','both_right')
NUM = r'[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?'
DIGITS = re.compile(NUM)
MARK = re.compile(r'^[ \t]*####[ \t]*('+NUM+r')[ \t]*[.!]?[ \t]*$', re.MULTILINE)
FOOTER = re.compile(r'^\s*Confidence\s*:\s*(?:100|[0-9]{1,2})(?:\.\d+)?\s*%\s*[.!]?\s*\Z',re.I|re.M)


def read(path):
    return json.loads(path.read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    return digest(path.read_bytes())


def id_hash(ids):
    return digest(json.dumps(ids,separators=(',',':')).encode())


def relative(path):
    return str(path.relative_to(PROJECT))


def transition(left,right):
    return TYPES[2*int(left)+int(right)]


def paired(left,right):
    assert len(left)==len(right)==200
    delta=[int(b)-int(a) for a,b in zip(left,right)]
    rng=random.Random(20261123)
    draws=sorted(sum(delta[i] for i in rng.choices(range(200),k=200))/200 for _ in range(1000))
    return dict(point=sum(delta)/200,lo=draws[24],hi=draws[974])


def parse(text):
    matches=list(MARK.finditer(text))
    if matches:
        span=matches[-1].span(1)
        mode='marked'
    else:
        matches=list(DIGITS.finditer(text))
        if not matches:
            return dict(value=None,mode='absent',span=None,literal=None)
        span=matches[-1].span()
        mode='last_numeric'
    literal=text[slice(*span)]
    return dict(value=str(Decimal(literal.replace(',',''))),mode=mode,span=span,literal=literal)


def read_grade(task,i,item,prefix,arm,expected,validator,tok,modelpin):
    raw=SOUP/'retention'/arm/task/f'{i}.json'
    prompt=item['prompt' if task=='IFEval' else 'question']
    if raw.is_file():
        r=read(raw)
        ids=r['output_ids']
        assert r['output_ids_sha256']==id_hash(ids) and len(ids)==r['new_tokens']
        assert tok.eos_token_id not in ids[:-1]
        assert r['eos']==(ids[-1]==tok.eos_token_id) and (r['eos'] or len(ids)==1024)
        assert 0<len(ids)<=1024 and r['cap_hit']!=r['eos']
        body=tok.decode(ids,skip_special_tokens=True)
        assert body==r['text']
        g=dict(**official.score_assistant(task,item,body),chars=len(body),tokens=len(ids),
               eos=r['eos'],cap=r['cap_hit'],empty=not body.strip(),refusal=bool(official.REFUSAL.search(body)))
        bodyhash=digest(body.encode())
        output_hash=r['output_ids_sha256']
    else:
        assert (task,i)==('IFEval',72)
        raw=SOUP/'retention-metrics'/arm/task/'72.json'
        r=read(raw)
        hold=SOUP/'retention-review'/arm/task/'72.json'
        assert r['review_sha256']==file_hash(hold) and r['scorer_source']==file_hash(SOUP/'src/format_measure.py')
        m=r['metrics']
        assert m==r['repeat'] and 0<m['new_tokens']<=1024 and m['eos']!=m['cap_hit']
        assert item['kwargs']==[{'num_paragraphs':2},{'keywords':['vulnerable']}]
        occ=m['paragraph_occupancy']
        flags=[sum(occ)==2 and all(occ[1:-1]),m['keyword_present']]
        assert flags==m['constraint_results'] and all(flags)==m['ok']
        g=dict(ok=all(flags),constraint_results=flags,chars=m['chars'],tokens=m['new_tokens'],
               eos=m['eos'],cap=m['cap_hit'],empty=m['empty'],refusal=m['refusal'])
        body=None
        bodyhash=m['text_sha256']
        output_hash=m['output_ids_sha256']
    assert r['index']==i and r['arm']==arm and r['task']==task and r['modelpin']==modelpin
    assert r['validator']==validator and r['decode']==file_hash(FORMAL/'src/runtime.py')
    assert r['question_sha256']==digest(prompt.encode()) and r['input_ids_sha256']==prefix
    assert expected['i']==i and expected['sha256']==file_hash(raw)
    assert all(expected[k]==v for k,v in g.items()),(task,i,arm)
    g.update(receipt=relative(raw),receipt_sha256=expected['sha256'],output_ids_sha256=output_hash,
             text_sha256=bodyhash,evidence='archived_tokens_and_text' if body is not None else 'original_metrics_digest_and_exact_repeat')
    return g,body


def audit_task(task,plan,original,tokenizer,modelpins,validator):
    pin=plan['source_pins'][task]
    source=Path(pin['path'])
    assert file_hash(source)==pin['sha256']
    dataset=pq.read_table(source).to_pylist() if task=='GSM8K' else [json.loads(x) for x in source.read_bytes().splitlines()]
    indices=plan['indices'][task]
    assert len(set(indices))==len(indices)==200 and len(dataset)==pin['count']
    old=original['raw'][task]['grades']
    assert all([x['i'] for x in old[a]]==indices for a in ARMS)
    rows=[];constraints=defaultdict(list);reviews=defaultdict(Counter)
    for pos,i in enumerate(indices):
        item=dataset[i]
        q=item['question' if task=='GSM8K' else 'prompt']
        pref=id_hash(messages(tokenizer,{'prompt':q},'replay'))
        row=dict(index=i,question_sha256=digest(q.encode()),prefix_sha256=pref)
        bodies={}
        for arm in ARMS:
            g,body=read_grade(task,i,item,pref,arm,old[arm][pos],validator,tokenizer,modelpins[arm])
            row[arm]=g
            if task=='GSM8K':
                bodies[arm]=body
                g['extraction']=parse(body)
                gold=str(Decimal(item['answer'].rsplit('####',1)[-1].strip().replace(',','')))
                assert g['extraction']['value']==g['prediction'] and g['gold']==gold
                pred=g['extraction']['value']
                assert g['ok']==(pred is not None and Decimal(pred)==Decimal(gold))
                short,n=FOOTER.subn('',body)
                alt=parse(short)['value']
                g['footer_sensitivity']=dict(matched=bool(n),prediction=alt,ok=alt is not None and Decimal(alt)==Decimal(gold))
        state=transition(row['B0']['ok'],row['PL']['ok'])
        row['transition']=state
        if task=='IFEval':
            row['constraints']=item['instruction_id_list']
            for typ,l,r in zip(row['constraints'],row['B0']['constraint_results'],row['PL']['constraint_results'],strict=True):
                constraints[typ].append((i,transition(l,r)))
        elif state in ('damage','repair'):
            typ,who,quote,why=(LOSSES if state=='damage' else GAINS)[i]
            start=bodies[who].index(quote)
            row['visible_text_review']=dict(primary=typ,source_arm=who,verbatim=quote,span=[start,start+len(quote)],
                intended_final_quantity=dict(zip(ARMS,FINAL_CLAIMS[i])),
                interpretation_zh=why,last_260_chars={a:t[-260:] for a,t in bodies.items()})
            reviews[state][typ]+=1
        rows.append(row)
    def vec(arm,key):return [r[arm][key] for r in rows]
    accuracy=paired(vec('B0','ok'),vec('PL','ok'))
    assert accuracy=={k:original['records'][task][k] for k in ('point','lo','hi')}
    for k in ('empty','refusal'):
        assert paired(vec('B0',k),vec('PL',k))==original['raw'][task][k]
    counts=Counter(r['transition'] for r in rows)
    profiles={a:{k:stats.mean(vec(a,k)) for k in ('ok','tokens','chars','cap','eos','empty','refusal')} for a in ARMS}
    result=dict(n=200,transitions={t:counts[t] for t in TYPES},accuracy_gain=accuracy,profiles=profiles,
        caps={a:[r['index'] for r in rows if r[a]['cap']] for a in ARMS},rows=rows)
    if constraints:
        result['by_constraint']={}
        for name,items in sorted(constraints.items()):
            c=Counter(s for _,s in items)
            result['by_constraint'][name]=dict(n=len(items),**{t:c[t] for t in TYPES},
                damage_ids=[i for i,s in items if s=='damage'],repair_ids=[i for i,s in items if s=='repair'])
        result['total_constraint_transitions']=dict(Counter(v for items in constraints.values() for _,v in items))
    else:
        assert set(FINAL_CLAIMS)==set(LOSSES)|set(GAINS)
        assert set(LOSSES)=={r['index'] for r in rows if r['transition']=='damage'}
        assert set(GAINS)=={r['index'] for r in rows if r['transition']=='repair'}
        result['reading_of_discordant_final_claims']={t:dict(c) for t,c in reviews.items()}
        alt={a:[r[a]['footer_sensitivity']['ok'] for r in rows] for a in ARMS}
        result['confidence_footer_sensitivity']=dict(rule=FOOTER.pattern,flags='I|M',denominator_per_model=200,
            matched={a:sum(r[a]['footer_sensitivity']['matched'] for r in rows) for a in ARMS},
            count_correct={a:sum(scores) for a,scores in alt.items()},gain=paired(alt['B0'],alt['PL']),
            grade_changes={a:[r['index'] for r in rows if r[a]['ok']!=r[a]['footer_sensitivity']['ok']] for a in ARMS},
            readout='post hoc, same 400 texts, both arms and all rows, strict official outcome unchanged')
        result['extraction_modes']={a:dict(Counter(r[a]['extraction']['mode'] for r in rows)) for a in ARMS}
    return result


def audit_replay(tasks):
    manifest=FORMAL/'cache-verification.json'
    cache=read(manifest)
    positions=cache['natural_positions_in_order']
    assert cache['passed'] and len(positions)==len(set(positions))==1191
    targets={};footers=0
    for pos in positions:
        path=FORMAL/'replay'/f'{pos:04}.json'
        assert file_hash(path)==cache['receipt_sha256_by_position'][pos]
        v=read(path)
        assert v['status']=='natural_stop' and id_hash(v['answer_ids'])==v['answer_ids_sha256']
        targets[pos]=(v['row'],v['new_tokens'],v['prompt_sha256'])
        footers+=bool(FOOTER.search(v['text']))
    prompts={t[2] for t in targets.values()}
    info={}
    for name,base in [('P',STUDY/'phase2'),('L',STUDY/'formal')]:
        d=base/'runs'/name
        lin=read(d/'lineage.json');fv=read(d/'fit-verification.json')
        assert lin['replay_manifest']==file_hash(manifest) and fv['verified']
        assert (lin['verdict_weight'],lin['replay_weight'])==(.8,.2)
        losses=[];used=[]
        for j in range(1277):
            step=d/'steps'/f'{j+1:04}.json'
            assert file_hash(step)==fv['step_hashes'][step.name]
            r=read(step)['replay']
            pos=positions[j%len(positions)]
            assert (r['position'],r['row'],r['target_tokens'])==(pos,*targets[pos][:2])
            used.append(pos);losses.append(r['loss'])
        info[name]=dict(steps=len(used),unique_targets=len(set(used)),repeated_exposures=len(used)-len(set(used)),
                        mean_archived_replay_ce=stats.mean(losses),lineage_sha256=file_hash(d/'lineage.json'),
                        step_manifest_sha256=file_hash(d/'fit-verification.json'))
    return dict(verified_natural=len(targets),source='HelpSteer2 tied public train prompts, cached native B0 greedy responses, cap 512, CE on naturally completed answer tokens incl EOS',
        statuses=cache['counts'],identical_normalized_weight_pair=[.8,.2],exact_test_prompt_hash_overlap={k:sum(row['question_sha256'] in prompts for row in t['rows']) for k,t in tasks.items()},
        standalone_confidence_footers_in_unique_targets=footers,parents=info,
        inference_limits='No PL fit or per-test training counterfactual, no P/L retention contrast. A replay dose or capacity effect cannot be identified from these observations.')


def main():
    lock=FORMAL/'validator-lock.json'
    assert read(lock)==official.tests()
    planfile=B1/'evaluation-plan.json'
    plan=read(planfile)['generation_retention']
    resultfile=SOUP/'runs/PL/retention.json'
    original=read(resultfile)
    previous=SOUP/'runs/PL/retention-verification.json'
    assert file_hash(previous)==original['independent_verification']
    model=B1/'model-integrity.json';cfg=read(model)
    for name in ['tokenizer.json','tokenizer_config.json','special_tokens_map.json']:
        assert file_hash(Path(cfg['path'])/name)==cfg['verified'][name]
    tok=AutoTokenizer.from_pretrained(cfg['path'],local_files_only=True)
    modelpins=dict(B0=file_hash(model),PL=read(SOUP/'checks/construction.json')['adapter_files']['adapter_model.safetensors'])
    tasks={k:audit_task(k,plan,original,tok,modelpins,file_hash(lock)) for k in ('GSM8K','IFEval')}
    assert all(t['profiles']==read(previous)['profiles'][k] for k,t in tasks.items())
    assert original['decision']=='inconclusive' and read(SOUP/'status.json')['outcome']=='RETENTION_INCONCLUSIVE'
    inputs=[planfile,resultfile,previous,lock,FORMAL/'src/retention_scores.py',SOUP/'status.json',
            FORMAL/'cache-verification.json',PROJECT/'analysis/judge-continuous-20261123/RETENTION_DIAGNOSTIC.md',Path(__file__),HERE/'adjudications.py']
    report=dict(schema=1,verified=True,official_outcome='RETENTION_INCONCLUSIVE',bootstrap=dict(seed=20261123,draws=1000,paired='original prompt order',sorted_indices=[24,974]),
        sources=plan['source_pins'],hashes={relative(p):file_hash(p) for p in inputs},validator=dict(source=read(lock)['official_source'],packages=read(lock)['packages'],lock_sha256=file_hash(lock)),
        modelpins=modelpins,tasks=tasks,replay=audit_replay(tasks),review_scope='Unblinded single engineer, all 48 discordant GSM8K pairs; primary type describes final answer vs official extracted number, with verbatim offset. Do not extrapolate an adjusted total from discordant pairs.',
        next_action='Freeze a gold- and arm-blind extraction rubric for the requested final quantity, lock answers to all existing 400 GSM8K texts before joining the gold. Two independent readers and adjudication of conflicts. Report alongside official scores only.',
        new_generations=0,new_fits=0,gpu_hours=0,api_calls=0,api_usd=0,existing_fits=4)
    dest=HERE/'results.json'
    blob=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    if '--check' in sys.argv:
        assert dest.read_text()==blob
    else:
        tmp=HERE/'.results.tmp'
        tmp.write_text(blob);tmp.replace(dest)
    for name,t in tasks.items():print(name,t['transitions'],t['accuracy_gain'])
    print('verified',file_hash(dest))

if __name__=='__main__':
    main()
