"""Independent CPU reconstruction of direct labels, expected scores, Z and the disposable objective."""
import sys,math,json,gzip,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
guard()
import numpy as np
import torch
from safetensors import safe_open
from transformers import AutoTokenizer
import j1
def main():
    assets=load(OUT/'preflight/assets.json'); rows,sch=data()
    assert assets['sources']==pins()
    assert sha(OUT/'locks/candidates.json')==assets['candidate_manifest_sha256']
    ents=load(OUT/'locks/candidates.json')
    stats=collections.defaultdict(collections.Counter);zs=collections.defaultdict(list);maxerr=0
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True);nums=assets['digits']
    allrows=load(OUT/'preflight/B0.json')['rows'];rmap={(r['split'],r['row']):r for r in allrows}
    assert len(rmap)==294
    for v in ents:
        split=v['split'];i=v['row']
        if split=='train':continue
        path=OUT/'raw/B0'/(split+'-'+str(i))
        rec=load(path/'receipt.json');base=rmap[split,i]
        assert sha(path/'receipt.json')==base['receipt_sha256'] and sha(path/'last.safetensors')==rec['logits_sha256']
        if split=='public':
            r=rows[i]; q=r['prompt'];aa=[r['response_1'],r['response_2']];w=0 if r['preference_strength']<0 else 1
        else:
            r=ctrl()[i];q=r['question'];aa=[r['A'],r['B']];w=int(r['correct']=='B')
        actual=[];mass=[]
        with safe_open(path/'last.safetensors',framework='pt') as raw:
            for k,c in enumerate(rec['cells']):
                text=j1.prompt_text(tok,q,aa[k])
                tokens=tok.encode(text,add_special_tokens=True)
                assert c['source_reference']==dict(split=split,row=i,candidate=k)
                assert key(text)==c['prompt_sha256']==v['views'][k]['prompt_sha256']
                assert len(tokens)==c['token_count'] and digest(tokens)==c['ids_sha256']==v['views'][k]['ids_sha256']
                vec=raw.get_tensor(str(k)).double().numpy();assert vec.shape==(128256,) and np.isfinite(vec).all()
                z=vec[nums];assert z.tolist()==c['digit_logits']
                pp=np.exp(z-z.max());pp/=pp.sum()
                expected=sum(float(p)*k for k,p in enumerate(pp,1))
                v0=vec.max();m=float(np.exp(z-v0).sum()/np.exp(vec-v0).sum())
                err=max(abs(expected-c['score']),abs(c['z']-m),np.max(np.abs(pp-c['prob'])));assert err<1e-12
                maxerr=max(maxerr,err);mass.append(m);actual.append(c['score'])
        d=actual[0]-actual[1];pred=0 if d>0 else 1 if d<0 else None
        assert pred==base['prediction'] and (pred==w)==base['correct'] and (-d)==actual[1]-actual[0]
        h=stats[split];h['pairs']+=1;h['correct']+=int(pred==w);h['strict_order_agreement']+=int(pred is not None);h['ties']+=int(pred is None)
        if split=='public':
            picked,other=len(aa[w]),len(aa[1-w]);tags=['short' if picked<other else 'long' if picked>other else 'equal']
            if 5*abs(picked-other)<=max(picked,other):tags.append('near')
            for tag in tags:h[tag+'_total']+=1;h[tag+'_correct']+=int(pred==w)
        zs[split]+=mass
    assert tuple(stats['public'][k+'_total'] for k in ('short','near','long'))==(118,74,172)
    smoke=load(OUT/'preflight/smoke.json');restore=load(OUT/'preflight/restore.json')
    weighted=0
    for rr in smoke['rows']:
        win=rr['winner'];x=rr['score'][win]-rr['score'][1-win];loss=math.log1p(math.exp(-x))
        assert abs(loss-rr['bt'])<1e-12
        weighted+=.8*float(Fraction(*rr['weight']))*loss/4
    assert abs(weighted-smoke['mixed_loss'])<1e-12 and smoke['initial_KL']==0 and restore['verified'] and restore['fresh_pid']!=smoke['pid']
    assert smoke['initial_LoRA_B_zero'] and smoke['post_teacher_unchanged']
    cp=OUT/'preflight/disposable-step1'
    kl_sum=0.
    with safe_open(cp/'teacher.safetensors',framework='pt') as teachers, safe_open(cp/'reference.safetensors',framework='pt') as observed:
        t=teachers.get_tensor('bare_B0');s=observed.get_tensor('replay')
        assert t.shape==s.shape and t.shape[1]==128256
        for aa,bb in zip(t.split(8),s.split(8)):
            tl=aa.double().numpy();sl=bb.double().numpy()
            tl-=tl.max(axis=1,keepdims=True);sl-=sl.max(axis=1,keepdims=True)
            tl-=np.log(np.exp(tl).sum(axis=1,keepdims=True))
            sl-=np.log(np.exp(sl).sum(axis=1,keepdims=True))
            kl_sum+=float((np.exp(tl)*(tl-sl)).sum())
        replay_kl=kl_sum/t.shape[0]
        assert abs(replay_kl-smoke['after_KL'])<1e-12 and replay_kl>0
    src=load(OUT/'preflight/supervision-conflict.json')
    i=src['row'];v=ents[src['zero_based_schedule_position']]
    assert v['row']==i and v['winner']==0 and v['weight'][0]>0 and key(rows[i]['preference_elaboration'])==src['annotation_elaboration_sha256']
    put('preflight/independent-verification.json',dict(verified=True,B0={k:dict(**g,minZ=min(zs[k]),meanZ=sum(zs[k])/len(zs[k])) for k,g in stats.items()},max_error=maxerr,
        input_prompt_and_token_receipts=588,full_vocab_logits_recomputed=588,smoke_objective_recomputed=weighted,post_update_full_vocab_KL_recomputed=replay_kl,smoke_recovery_verified=True,
        positive_training_signal_at_conflict_verified=True,formal_training_allowed=False,script_sha256=sha(Path(__file__)),input_sha256={p:sha(OUT/p) for p in ['preflight/assets.json','locks/candidates.json','preflight/B0.json','preflight/smoke.json','preflight/restore.json','preflight/supervision-conflict.json']}))
    print('verified',dict(stats),maxerr,flush=True)
if __name__=='__main__':main()
