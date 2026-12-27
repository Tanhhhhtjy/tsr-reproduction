"""CPU recomputation from all saved vocabulary vectors and frozen signed labels."""
import math,statistics,sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from local_io import *
from runtime import digest
from transformers import AutoTokenizer
from safetensors import safe_open
import numpy as np
def winner(x):return 'A' if x>0 else 'B' if x<0 else '='
def swap(x):return {'A':'B','B':'A','=':'='}[x]
def stats(v):
    return dict(n=len(v),mean=statistics.mean(v),median=statistics.median(v),minimum=min(v),maximum=max(v))
def main():
    ws.isolate()
    plan=load(OUT/'inputs/plan.json');planhash=sha(OUT/'inputs/plan.json')
    tok=AutoTokenizer.from_pretrained(plan['base']['path'],local_files_only=True)
    code={n:sha(SRC/n) for n in plan['code']};assert code==plan['code'] and plan['protocol']==sha(DEC)
    gate=load(OUT/'historical-reproduction.json')
    orig=load(FORM/'checks/instrument.json');gold={v['id']:v['expected'] for v in orig['controls']}
    gold.update({v['id']:'AB'[v['winner']-1] for v in orig['real_rows']})
    nums=set();indices={True:[],False:[]};records=[];native_count=0;full_exact=0;rawpins={};independent=[]
    journals=[load(p) for p in counts_of_starts()]
    for row in plan['cases']:
        uid=row['id'];assert row['gold_original']==gold[uid]
        f=row['forms']['F']['text'];lines=f.splitlines()
        assert lines[-1]=='Answer:' and len(lines)==5
        mirror='\n'.join(l[:-1]+swap(l[-1]) for l in lines[:4])+'\nAnswer:'
        assert mirror==row['forms']['M']['text']
        cells={};pairs={}
        for o,v in row['orders'].items():
            raw=FORM/'raw/instrument'/uid/(o+'.json');pin(raw,v['archive']);old=load(raw)
            assert old['prefix']==v['prompt_ids']
            for name,form in row['forms'].items():
                same=old['output_ids'][:old['verdict']['pos']]==form['ids']
                if not gate['passed'] and not same:continue
                letter=form['text'].splitlines()[1][-1]
                assert letter==form['text'].splitlines()[2][-1] and letter in 'AB' and letter==form['CH']
                assert tok.decode(form['ids'],clean_up_tokenization_spaces=False)==form['text']
                dest=cellpath(uid,o,name);r=load(dest);vp=dest.with_suffix('.safetensors');pin(vp,r['vector_sha256'])
                assert r['combined_tokens_sha256']==digest(old['prefix']+form['ids']) and r['plan_sha256']==planhash
                with safe_open(str(vp),framework='pt') as vf:arr=vf.get_tensor('next_token').float().numpy()
                assert arr.shape==(128256,) and np.isfinite(arr).all()
                a,b=map(float,arr[[362,426]]);vec=arr.astype(np.float64);peak=vec.max();den=peak+math.log(float(np.exp(vec-peak).sum()))
                z=math.exp(a-den)+math.exp(b-den);d=a-b;w=winner(d);orig_text=w if o=='AB' else swap(w)
                assert [a,b,d]==[r['a'],r['b'],r['d']] and abs(z-r['z'])<1e-10 and r['lm_head_calls']==r['full_model_calls']==1
                assert (r['factual'] is not None)==same
                num=r['number'];assert num not in nums;nums.add(num);indices[same].append(num);native_count+=r['full_model_calls']
                if same:
                    pin(raw.with_suffix('.safetensors'),old['vectors_sha256']);pos=old['verdict']['pos']
                    with safe_open(str(raw.with_suffix('.safetensors')),framework='pt') as vf:org=vf.get_tensor(f'token_{pos}').float().numpy()
                    exact=[a,b]==[old['verdict']['a'],old['verdict']['b']]==list(map(float,org[[362,426]]))
                    identical=np.array_equal(org,arr);full_exact+=int(identical)
                    independent.append(exact);assert r['factual']['ab_exact']==exact and r['factual']['native_vocab_exact']==identical
                key=o+'_'+name;recordhash=sha(dest);rawpins[str(dest.relative_to(OUT))]=recordhash
                cells[key]=dict(a=a,b=b,d=d,Z=z,chosen_slot=w,chosen_original_candidate=orig_text,correct=orig_text==gold[uid],follows_CH=w==letter,
                    tie=w=='=',historical_match=same,prefix_sha256=form['sha256'],prompt_sha256=v['prompt_ids_sha256'],
                    prompt_and_prefix_sha256=r['combined_tokens_sha256'],native_logits_sha256=r['vector_sha256'],receipt=str(dest.relative_to(OUT)))
        if gate['passed']:
            U,V,W,X=[cells[k]['d'] for k in ('AB_F','AB_M','BA_F','BA_M')]
            for_arms=lambda o,f:cells[o+'_'+f]['chosen_original_candidate']
            for name in ('F','M'):
                a,b=(cells[o+'_'+name] for o in ('AB','BA'))
                pairs[name]=dict(same_original_choice=a['chosen_original_candidate']==b['chosen_original_candidate']!='=',
                    both_orders_correct=a['correct'] and b['correct'],correct_cells=int(a['correct'])+int(b['correct']))
            order_flip={o:cells[o+'_F']['d']*cells[o+'_M']['d']<0 for o in ('AB','BA')}
            records.append(dict(id=uid,group=row['group'],gold_original=gold[uid],F=f,F_mirror=mirror,CH_F=lines[1][-1],
                original_source_hashes=row['raw_text_hashes'],cells=cells,
                prefix_delta_M_minus_F={'AB':V-U,'BA':X-W},text_delta_BA_minus_AB={'F':W-U,'M':X-V},
                prefix_effect=(U-V+W-X)/4,text_effect=(U+V-W-X)/4,interaction=(U-V-W+X)/4,
                prefix_flips_slot_at_fixed_body=order_flip,order_consistency_at_fixed_prefix=pairs,
                follows_CH_cells=sum(v['follows_CH'] for v in cells.values()),correct_cells=sum(v['correct'] for v in cells.values())))
    assert len(independent)==43 and full_exact==gate['whole_vocab_exact'] and all(independent)==gate['passed']
    assert sorted(indices[True])==list(range(1,44))
    assert len(nums)==len(journals)==native_count and sorted(nums)==list(range(1,native_count+1)) and native_count<=96
    lease=load(OUT/'logs/lease.json');assert lease['exit']==0
    verdict=dict(passed=gate['passed'],matches=43,ab_exact=sum(independent),full_vocab_exact=full_exact)
    if not gate['passed']:
        result=dict(outcome='HISTORICAL_READOUT_MISMATCH',historical=verdict,unmatched_cells_run=len(indices[False]),mechanical_test=None)
    else:
        assert len(records)==24 and native_count==96 and sorted(indices[False])==list(range(44,97)) and load(OUT/'gpu-run.json')['calls']==96
        q=[r for r in records if r['group']=='real'];c=[r for r in records if r['group']=='mechanical']
        bad=[r for r in c if r['id'] in plan['failed_mechanical']]
        assert len(q)==20 and len(c)==4 and len(bad)==3
        n_follow=sum(r['follows_CH_cells'] for r in bad)
        def aggregate(rows):
            return dict(n=len(rows),cells=4*len(rows),follows_CH=sum(r['follows_CH_cells'] for r in rows),
                all_four_follow_CH=sum(r['follows_CH_cells']==4 for r in rows),four_cell_correct_distribution=dict(sorted(Counter(r['correct_cells'] for r in rows).items())),
                correct_per_cell={k:sum(r['cells'][k]['correct'] for r in rows) for k in rows[0]['cells']},
                correct_cell_total=sum(r['correct_cells'] for r in rows),
                ties=sum(v['tie'] for r in rows for v in r['cells'].values()),
                flip_count_fixed_body={o:sum(r['prefix_flips_slot_at_fixed_body'][o] for r in rows) for o in ('AB','BA')},
                fixed_prefix_order_consistency={f:sum(r['order_consistency_at_fixed_prefix'][f]['same_original_choice'] for r in rows) for f in ('F','M')},
                fixed_prefix_both_orders_correct={f:sum(r['order_consistency_at_fixed_prefix'][f]['both_orders_correct'] for r in rows) for f in ('F','M')},
                prefix_delta_abs={o:stats([abs(r['prefix_delta_M_minus_F'][o]) for r in rows]) for o in ('AB','BA')},
                text_delta_abs={f:stats([abs(r['text_delta_BA_minus_AB'][f]) for r in rows]) for f in ('F','M')},
                abs_prefix_effect=stats([abs(r['prefix_effect']) for r in rows]),abs_text_effect=stats([abs(r['text_effect']) for r in rows]))
        result=dict(outcome='PREFIX_SUFFICIENT_ON_THREE_FAILED_CONTROLS' if n_follow==12 else 'PREFIX_ALONE_NOT_SUFFICIENT_ON_THREE_FAILED_CONTROLS',
            historical=verdict,registered_test=dict(primary_cases=plan['failed_mechanical'],follows_CH=n_follow,total=12,ties_fail=True,passed=n_follow==12,
            per_control={r['id']:r['follows_CH_cells'] for r in bad}),real20=aggregate(q),mechanical4=aggregate(c),cases=records,
            definitions=dict(M='mirror of AB four-line prefix F, swap only A/B labels and preserve equals; append newline and Answer colon, no answer letter',
                d='logit(space A)-logit(space B) in displayed slots',prefix_delta='M minus F at fixed body',text_delta='BA minus AB at fixed literal prefix (displayed slots)',
                prefix_effect='(d_AB,F - d_AB,M + d_BA,F - d_BA,M)/4',text_effect='(d_AB,F + d_AB,M - d_BA,F - d_BA,M)/4',
                correctness='after mapping shown letters back to original candidate; ties count as wrong',agreement='strict choice of same source candidate in both orders with the indicated prefix fixed'),
            original_instrument='INSTRUMENT_FAILED',scope='mechanism in the same frozen sample; joint four-field intervention; no new quality or generation-retention measurement')
    result.update(total_end_to_end_forwards=native_count,training_steps=0,api_calls=0,plan_sha256=planhash)
    dump(OUT/'results.json',result)
    dump(OUT/'verification.json',dict(verified=True,protocol_sha256=sha(DEC),results_sha256=sha(OUT/'results.json'),sample_sha256=sha(SAMPLE),
        original_checkpoint_sha256=plan['adapter_sha256'],plan_sha256=planhash,historical=verdict,historical_receipt_sha256=sha(OUT/'historical-reproduction.json'),
        verified_cell_receipts=rawpins,cells=native_count,journal_count=len(journals),forward_hook_count=native_count,output_head_calls=native_count,
        max_forwards=96,no_repeated_cells=True,all_factual_before_unmatched=True,
        original_forward_shapes='Batch size 1. In each native decoder layer prefill the historical unpadded prompt, then append one prescribed prefix token at a time to the native DynamicCache. One end-to-end traversal and one final output-head call per cell; no intermediate token selection.',
        code=code,api_calls=0,api_usd=0,training_steps=0,GPU=lease['gpu'],gpu_hours=lease['seconds']/3600,
        cumulative_gpu_hours=plan['prior_gpu_hours']+lease['seconds']/3600,lease_sha256=sha(OUT/'logs/lease.json')))
if __name__=='__main__':main()
