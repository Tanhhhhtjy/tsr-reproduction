import sys
from collections import defaultdict, Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
from common import read_rows,turns

def main():
    isolate()
    cfg=read(WORK/'capacity/summary.json')
    pin(WORK/'capacity/summary.json',read(WORK/'capacity/status.json')['summary_sha256'])
    pin(REPAIR/'summary.json',read(REPAIR/'status.json')['summary_sha256'])
    fit=read(PARENT/'fit-verification.json')
    assert fit['verified'] and fit['steps']==1277 and len(cfg['cumulative_fits'])==6
    adapter_hash=fit['adapter']
    cp=read(PARENT/'committed.json')
    assert cp['step']==1277 and cp['hashes']['adapter_model.safetensors']==adapter_hash
    for name in ('adapter_config.json','adapter_model.safetensors'): pin(ADAPTER/name,cp['hashes'][name])
    model=read(B1/'model-integrity.json')
    for name,h in model['verified'].items():pin(Path(model['path'])/name,h)
    for path,h in read(REPAIR/'checks/shared.json')['source_hashes'].items():pin(path,h)
    old=read(PARENT/'development.json')
    pin(PARENT/'development.json',read(PARENT/'public-verification.json')['public_receipt'])
    rows=read_rows();idx=read(B1/'schedule.json')['validation_direct'];assert len(set(idx))==len(idx)==290
    groups=defaultdict(list)
    for i in idx:
        path=PARENT/'public'/f'{i}.json';pin(path,old['readout_hashes'][str(i)])
        row=rows[i];r=read(path)
        assert r['row']==i and r['prompt_sha256']==text_hash(row['prompt'])
        x=r['logits'][0]-r['logits'][1];y=r['logits'][2]-r['logits'][3]
        err='switch_or_tie' if x*y>=0 else ('stable_correct' if r['winner']==r['prediction'] else 'stable_wrong')
        group=(err,r['winner_length'],'multi' if len(turns(row['prompt']))>1 else 'single')
        key=text_hash(f'PL-R-CoT/{SEED}/{i}/{r["prompt_sha256"]}')
        groups[group].append(dict(row=i,selection_hash=key,stratum=list(group),prompt_sha256=r['prompt_sha256'],
             A_sha256=text_hash(row['response_1']),B_sha256=text_hash(row['response_2']),baseline_receipt=sha(path)))
    # Equal coverage first; among equally represented strata choose largest remaining support.
    pool={g:sorted(rr,key=lambda v:v['selection_hash']) for g,rr in groups.items()}
    taken=Counter();chosen=[]
    while len(chosen)<20:
        g=min((g for g,v in pool.items() if taken[g]<len(v)),key=lambda g:(taken[g],-(len(pool[g])-taken[g]),g))
        chosen.append(pool[g][taken[g]]);taken[g]+=1
    controls=read(MECHANICAL)['mechanical_controls'];assert [c['correct'] for c in controls]==list('ABAB')
    sample=dict(real=chosen,controls=controls,control_source_sha256=sha(MECHANICAL),
        strata=[dict(key=list(g),available=len(groups[g]),frozen=taken[g]) for g in sorted(groups)],
        selection='Stratify by PL-R stable correct / stable wrong / switch or tie, human winner length, and turns. Allocation: lowest selected count, greatest remaining support, lexicographic stratum. Within stratum: ascending SHA-256 of PL-R-CoT/20261123/row/prompt_hash.',
        seed=SEED,cot_outputs_seen=0)
    frozen_write(OUT/'sample.json',sample)
    important=[DECISION,MECHANICAL,B1/'schedule.json',B1/'model-integrity.json',B1/'src/common.py',B1/'formal/src/runtime.py',
        B1/'sources/preference.jsonl.gz',PARENT/'fit-verification.json',PARENT/'development.json',PARENT/'public-verification.json',
        REPAIR/'src/adapter.py',WORK/'capacity/summary.json',OUT/'sample.json',SRC/'shared.py',SRC/'freeze.py']
    lock=dict(input_sha256={str(p):sha(p) for p in important},previous_hours=cfg['gpu_hours'],previous_fits=cfg['cumulative_fits'],
        arm='PL-R-CoT',step=1277,adapter=cp['hashes']['adapter_model.safetensors'],adapter_config=cp['hashes']['adapter_config.json'],
        model_manifest=model,system_prompt=PROMPT,system_prompt_sha256=text_hash(PROMPT),seed=SEED,max_new_tokens=MAX_NEW,greedy=True,
        parse='Unique exact Answer: A or Answer: B line at the end; ignore terminal whitespace. No extraction from prose; no label forcing.',
        verdict_logits='Native greedy logits at the actual generated letter token. Compare A/B with the same leading whitespace as that token. No extra logits query after verdict or EOS.',
        denominator='40 real directions for primary parsing and Z; min and mean only over observed verdict positions, full gate requires all 40; agreement requires both valid and strict opposite orientations. Four controls both orders must select correct.',
        hashes_verified_before_generation=True)
    frozen_write(OUT/'locks/input.json',lock)
    progress('sample frozen',real_pairs=20,control_pairs=4,prior_gpu_hours=cfg['gpu_hours'],next_action='instrument')
if __name__=='__main__':main()
