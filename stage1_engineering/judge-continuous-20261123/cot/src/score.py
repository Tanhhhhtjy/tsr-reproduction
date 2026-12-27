"""Re-read actual decoded output and archived whole-vocabulary logits, separately from generation."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
import math
import statistics
from collections import Counter
from common import read_rows
from validation import boot_paired
from safetensors import safe_open
from transformers import AutoTokenizer
import numpy as np

def check_raw(key,item,flip,folder,tok,lock):
    p=OUT/'raw'/folder/(key+('-ba' if flip else '-ab')+'.json')
    r=read(p);text,ids=render(tok,item,flip)
    assert r['stage']==folder and r['case']==key and r['flip']==flip
    assert r['adapter']==lock['adapter'] and r['sample']==sha(OUT/'sample.json')
    assert r['rendered_prompt']==text and r['prompt_sha256']==text_hash(text)
    assert r['prefix_ids']==ids and ids_hash(ids)==r['prefix_sha256']
    generated=r['generated_ids'];assert ids_hash(generated)==r['generated_ids_sha256'] and 0<len(generated)<=MAX_NEW
    eos=generated[-1]==tok.eos_token_id
    assert r['eos']==eos and tok.eos_token_id not in generated[:-1] and (eos or len(generated)==MAX_NEW)
    decode=lambda x:tok.decode(x,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    content=generated[:-1] if eos else generated
    output=decode(content);assert r['output']==output and text_hash(output)==r['output_sha256']
    lines=output.rstrip().split('\n');legal={'Answer: A':'A','Answer: B':'B'}
    verdict=legal.get(lines[-1]) if sum(line in legal for line in lines)==1 else None
    assert r['parsed_letter']==verdict
    fn=OUT/r['vectors'];pin(fn,r['vectors_sha256'])
    with safe_open(str(fn),framework='pt',device='cpu') as tensors:
        assert set(tensors.keys())=={f'step_{j}' for j in r['vector_positions']}
        for at in r['vector_positions']:
            vec=tensors.get_tensor(f'step_{at}').float().numpy()
            assert len(vec)==128256 and np.isfinite(vec).all() and int(np.argmax(vec))==generated[at]
        if verdict and r['verdict']:
            v=r['verdict'];j=v['step'];assert decode(content[:j+1]).rstrip()==output.rstrip()
            token=decode([content[j]]);assert token in (verdict,' '+verdict)
            letters=[tok.encode(token[:-1]+x,add_special_tokens=False) for x in 'AB']
            assert all(len(x)==1 for x in letters) and v['token_ids']==[x[0] for x in letters]
            vec=tensors.get_tensor(f'step_{j}').double().numpy()
            a,b=vec[v['token_ids']].tolist()
            m=float(np.max(vec));den=m+math.log(float(np.exp(vec-m).sum()))
            z=math.exp(a-den)+math.exp(b-den)
            assert abs(den-v['logsumexp'])<1e-10 and abs(z-v['z'])<1e-10 and [a,b]==[v['a'],v['b']]
            assert v['chosen_id']==content[j] and not r['parse_error']
            return dict(letter=verdict,margin=a-b,z=z,eos=eos,tokens=len(generated),reason_chars=r['reason_chars'],receipt=sha(p))
    assert r['parse_error'] and r['verdict'] is None
    return dict(letter=verdict,margin=None,z=None,parse_error=r['parse_error'],eos=eos,tokens=len(generated),reason_chars=r['reason_chars'],receipt=sha(p))

def evaluate(stage):
    isolate()
    lock=read(OUT/'locks/input.json');plan=read(OUT/'sample.json');tok=AutoTokenizer.from_pretrained(lock['model_manifest']['path'],local_files_only=True)
    sample_keys={'row-'+str(r['row']) for r in plan['real']}
    if stage=='public':
        assert read(OUT/'checks/instrument.json')['passed']
        idx=read(B1/'schedule.json')['validation_direct'];data=read_rows();cases=[('row-'+str(i),data[i]) for i in idx]
    else:cases=list(inputs())
    real=[];mechanical=[];records={};prev=[];b0=[];prev_agree=[]
    for key,item in cases:
        is_control=key.startswith('control-')
        folder='instrument' if stage=='instrument' or key in sample_keys else 'public'
        ab,ba=[check_raw(key,item,f,folder,tok,lock) for f in [False,True]]
        margins=(ab['margin'],ba['margin'])
        complete=all(d is not None for d in margins)
        anti=(margins[0]-margins[1])/2 if complete else None
        pred=1 if anti is not None and anti>0 else 2 if anti is not None and anti<0 else 0
        agree=bool(complete and margins[0]*margins[1]<0)
        detail=dict(ab=ab,ba=ba,margin=anti,prediction=pred,agree=agree)
        if is_control:
            gold=plan['controls'][int(key.split('-')[1])-1]['correct']
            opposite='B' if gold=='A' else 'A'
            good=agree and (ab['letter'],ba['letter'])==(gold,opposite)
            detail.update(correct_both=good,expected=[gold,opposite]);mechanical.append(good)
        else:
            win=1 if item['preference_strength']<0 else 2
            a,b=[len(item['response_'+str(j)]) for j in (win,3-win)]
            detail.update(gold=win,ok=pred==win,short=a<b,near=5*abs(a-b)<=max(a,b));real.append(detail)
            i=key.split('-')[1];orig=read(PARENT/'public'/f'{i}.json')
            prev.append(int(orig['prediction']==win));prev_agree.append(orig['agreement'])
            b0.append(int(read(B1/'formal/public/B0'/f'{i}.json')['prediction']==win))
        records[key]=detail
    directions=[r[k] for r in real for k in ('ab','ba')]
    masses=[v['z'] for v in directions if v['z'] is not None]
    agrees=sum(r['agree'] for r in real);observed=len(masses);denom=len(directions)
    min_z=min(masses,default=None);avg=statistics.mean(masses) if masses else None
    common=dict(real_pairs=len(real),real_directions=denom,valid_verdict_lines=sum(v['letter'] is not None for v in directions),
        measurable_verdict_positions=observed,min_z_observed=min_z,mean_z_observed=avg,agree=agrees,
        nonempty_reasons=sum(bool(v['reason_chars']) for v in directions),
        nonempty_reasons_within_120_chars=sum(0<(v['reason_chars'] or 0)<=120 for v in directions),
        parse_errors=dict(Counter(v['parse_error'] for v in directions if v.get('parse_error'))),
        real_eos=sum(v['eos'] for v in directions),mechanical_both_correct=sum(mechanical),mechanical_total=len(mechanical),
        raw_receipts=len(records)*2,records=records)
    mass_gates=dict(min_z=observed==denom and min_z>=.5,mean_z=observed==denom and avg>=.9)
    if stage=='instrument':
        assert len(real)==20 and denom==40 and len(mechanical)==4
        gates=dict(parse=common['valid_verdict_lines']==40,**mass_gates,agreement=agrees>=16,mechanical=sum(mechanical)==4)
    else:
        ok=[int(r['ok']) for r in real];n=len(real);assert n==290
        gain=boot_paired(b0,ok)
        bins={g:sum(r['ok'] for r in real if r[g]) for g in ('short','near')}
        long_ok=sum(ok)-bins['short']
        assert (sum(r['short'] for r in real),sum(r['near'] for r in real))==(118,74)
        gates=dict(gain=gain['lo']>0,agreement=agrees>=232,short=bins['short']>=65,near=bins['near']>=49,long=long_ok>=146,**mass_gates)
        common.update(ok=sum(ok),short_ok=bins['short'],near_ok=bins['near'],long_ok=long_ok,gain_B0=gain,
            paired_PLR_accuracy=boot_paired(prev,ok),paired_PLR_agreement=boot_paired(prev_agree,[r['agree'] for r in real]))
    write(OUT/'checks'/(stage+'.json'),dict(**common,gates=gates,passed=all(gates.values()),verified=True,
              verifier_sha256=sha(Path(__file__)),sample_sha256=sha(OUT/'sample.json'),
              inference_receipt=sha(OUT/'checks'/(stage+'-gpu.json'))))
if __name__=='__main__':evaluate(sys.argv[1])
