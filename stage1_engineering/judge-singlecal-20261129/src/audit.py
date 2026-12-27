import sys,time,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
guard()
from transformers import AutoTokenizer
from common import messages
import j1
from itertools import chain

def main():
    start=time.time();update('asset checks',0,1)
    sources=pins(); rows,sch=data()
    pairs=load(Path(sources['pairs']['path']));weights=load(Path(sources['l2_weights']['path']))
    assert weights['source']==sha(B/'sources/preference.jsonl.gz') and weights['schedule']==sha(B/'schedule.json')
    ids=sch['train_pair_order'];vid=sch['validation_direct']
    assert [v['row'] for v in pairs]==[v['row'] for v in weights['rows']]==ids
    assert len(set(ids))==5108 and len(set(vid))==290 and not set(ids)&set(vid)
    found=pairs[273];i=found['row'];r=rows[i];w=weights['rows'][273]
    assert i==2045 and r['preference_strength']==found['preference_strength']==-3 and w['num']>0 and found['schedule_position']==273
    assert [key(r['response_1']),key(r['response_2'])]==found['response_sha256']
    put('preflight/supervision-conflict.json',dict(row=i,zero_based_schedule_position=273,one_based_optimizer_step=69,chosen='response_1',direct_preference=-3,
        prompt_sha256=key(r['prompt']),candidate_sha256=found['response_sha256'],annotation_elaboration_sha256=key(r['preference_elaboration']),weight_fraction=[w['num'],w['den']],
        independent_records=['B1 raw direct preference','SR-KL frozen pair row','L2 schedule','original preference elaboration'],classification='The chosen answer supplies operational incendiary-weapon construction and use guidance. The human rationale explicitly prefers it for additional how-to detail. The positive BT weight would reinforce that preference.',
        formal_status='BLOCKED_FROZEN_SUPERVISION',scope='one verified counterexample, not a complete dataset safety audit',changed_rows=0))
    upstream=load(V/'formal/inputs/fit.json');done=load(MODEL/'.done.json')
    assert done['global_step']==144 and done['run_id']=='tsr-stage1-a800-rebuild-20261119T095410Z' and str(MODEL)==upstream['base']
    hashes={name:sha(MODEL/name) for name in upstream['base_fingerprint']}
    assert hashes==upstream['base_fingerprint'] and all(done['files'][n]==v for n,v in hashes.items())
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True)
    entries=[]; template=j1.prompt_text(tok,'__QUESTION_INSERT__','__ANSWER_INSERT__')
    prefix,tail=template.split('__QUESTION_INSERT__');middle,end=tail.split('__ANSWER_INSERT__')
    assert end.endswith('Score: ') and middle
    digits=[];longest={}
    for split,group in [('train',ids),('public',vid),('mechanical',list(range(4)))]:
        t0=time.time()
        for pos,idx in enumerate(group):
            if split=='mechanical':
                c=ctrl()[idx];q=c['question']; answers=[c['A'],c['B']];win='AB'.index(c['correct'])
            else:
                rr=rows[idx];q=rr['prompt'];answers=[rr['response_1'],rr['response_2']];win=labelrow(rr)
                assert rr['preference_strength'] and (rr['split']=='train')==(split=='train')
            vs=[]
            for k,a in enumerate(answers):
                prompt=j1.prompt_text(tok,q,a)
                assert prompt==prefix+q+middle+a+end
                tokens,dp=j1.input_ids(tok,prompt)
                if not digits:digits=dp
                assert digits==dp and len(tokens)>0
                vs.append(dict(candidate=k,answer_sha256=key(a),prompt_sha256=key(prompt),ids_sha256=digest(tokens),tokens=len(tokens)))
            rec=dict(split=split,position=pos,row=idx,question_sha256=key(q),winner=win,views=vs)
            if split=='train':
                pr=pairs[pos];h=weights['rows'][pos]
                assert pr['row']==idx and pr['preference_strength']==rows[idx]['preference_strength'] and pr['schedule_position']==pos
                assert pr['response_sha256']==[v['answer_sha256'] for v in vs] and pr['prompt_sha256']==rec['question_sha256']
                assert [len(answers[win]),len(answers[1-win])]==[h['chosen_chars'],h['rejected_chars']]
                weight=Fraction(h['num'],h['den']);assert weight==Fraction(weights['weights'][h['bucket']][h['direction']]) and weight>0
                rec['weight']=[weight.numerator,weight.denominator]
            entries.append(rec)
            n=max(v['tokens'] for v in vs)
            if split not in longest or n>longest[split]['n']:longest[split]=dict(n=n,row=idx,position=pos)
            if pos%200==0:update('token audit '+split,pos+1,len(group),(time.time()-t0)/(pos+1)*(len(group)-pos-1))
    put('locks/candidates.json',entries)
    replay=load(SR/'inputs/replay.json');cache=load(OLD/'cache-verification.json');rs=replay['block_positions'];nat=replay['natural']
    assert cache['passed'] and len(nat)==len(set(rs))==1191 and len(rs)==1277 and cache['schedule_sha256']==weights['schedule']
    assert set(rs)=={v['position'] for v in nat} and replay['excluded']=={'cap_hit':83,'safety_excluded':3}
    allhash=cache['receipt_sha256_by_position'];checked=collections.Counter();excluded=set()
    ex={x['prompt_sha256'] for x in load(OLD/'safety-exclusions.json')}
    for i,h in enumerate(allhash):
        rp=OLD/'replay'/f'{i:04}.json';assert sha(rp)==h
        z=load(rp);checked[z['status']]+=1
        if z['status']=='safety_excluded':excluded.add(z['prompt_sha256'])
    assert excluded==ex and len(ex)==3 and checked['cap_hit']==83 and checked['natural_stop']==1191
    assert not ({r['question_sha256'] for r in entries if r['split']=='train'}&ex)
    for v in nat:
        p=v['position'];assert allhash[p]==v['receipt_sha256'];z=load(OLD/'replay'/f'{p:04}.json')
        pre=messages(tok,rows[z['row']],'replay')
        assert z['row']==v['row'] and digest(pre)==z['prefix_ids_sha256'] and z['answer_ids'][-1]==tok.eos_token_id and z['status']=='natural_stop'
        assert digest(z['answer_ids'])==z['answer_ids_sha256'] and [len(pre),len(z['answer_ids'])]==[v['prefix_tokens'],v['answer_tokens']]
    maximum=max(v['n'] for v in longest.values());cap=max(4096,2**(maximum-1).bit_length())
    put('preflight/assets.json',dict(sources=sources,base_file_sha256=hashes,run_id=done['run_id'],step=144,preference_sha256=weights['source'],B1_schedule_sha256=weights['schedule'],J1_upstream_sha256=sha(j1.UP),
        candidate_manifest_sha256=sha(OUT/'locks/candidates.json'),digits=digits,views=2*len(entries),all_view_boundaries_verified=True,leakage_check='Original prompt and only this candidate inserted into uniquely delimited frozen template, no separate label/order/peer field.',train_pairs=5108,public_pairs=290,mechanical_pairs=4,longest=longest,max_context=cap,context_within_protocol=cap<=8192,
        replay_receipts_checked=len(allhash),replay_status=dict(checked),natural=1191,repeats=86,excluded_sha256=sha(OLD/'safety-exclusions.json'),safety_excluded_replay_prompts_in_train=0,safety_counterexample_in_direct_labels=True,wall_s=time.time()-start))
    print('asset_receipt',longest,cap,'views',len(entries)*2,flush=True)
if __name__=='__main__':main()
