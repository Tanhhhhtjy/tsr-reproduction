"""What is already true at the forward pass before a particular D1 block updates?
Only archived step metrics, token IDs and answer/question digests. No decoding or optimization.
"""
import ast,sys,math,re,unicodedata,collections,statistics as st
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import pyarrow as pa
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
def code_path():
    take(A/'BEFORE_UPDATE.md','c361a8dbac78fe19a9b20bb25c625fc142fe4474514e8e449d20635e6334955b')
    ts=LIB/'trl/trainer/dpo_trainer.py';tr=LIB/'transformers/trainer.py';acc=LIB/'accelerate/utils/deepspeed.py';ds=LIB/'deepspeed/runtime/engine.py'
    code={ts:['all_logps = per_token_logps.sum(-1)','logits = logratios - ref_logratios','if self.loss_type == "sigmoid":','-F.logsigmoid(self.beta * logits) * (1 - self.label_smoothing)','chosen_rewards = self.beta * (chosen_logps.to(device) - ref_chosen_logps.to(device)).detach()','rejected_rewards = self.beta * (rejected_logps.to(device) - ref_rejected_logps.to(device)).detach()', 'reward_accuracies = (chosen_rewards > rejected_rewards).float()','metrics[f"{prefix}rewards/accuracies"] = reward_accuracies.mean().cpu()','self.store_metrics(metrics, train_eval="train")','logs[key] = torch.tensor(metrics).mean().item()'],
        tr:['tr_loss = torch.tensor(0.0).to(args.device)','tr_loss_step = self.training_step(', 'self.state.global_step += 1','self._maybe_log_save_evaluate(tr_loss,','tr_loss_scalar = self._nested_gather(tr_loss).mean().item()','logs["loss"] = round(tr_loss_scalar','loss = self.compute_loss(model, inputs','self.accelerator.backward(loss,','if num_items_in_batch is None:', 'return loss.detach() / self.args.gradient_accumulation_steps', '"labels" in batch_samples[0]'],
        acc:['self.engine.backward(loss','self.engine.step()'],ds:['def is_gradient_accumulation_boundary(', 'return (self.micro_steps + 1) %', 'self.gradient_accumulation_steps() == 0', 'if self.is_gradient_accumulation_boundary():','self._take_model_step(lr_kwargs)'],
        ROOT/'src/frozen/third_party/TSR/alignment-handbook/scripts/run_dpo.py':['ref_model = model','if model_args.use_peft is True:', 'trainer = DPOTrainer(']}
    check={}
    for p,lines in code.items():
        txt=take(p).decode().splitlines()
        check[p.name]=[next(i for i,v in enumerate(txt,1)if w in v)for w in lines]
    body=take(ts).decode().split('class DPOTrainer(')[0]
    assert 'output["chosen_input_ids"]'in body and 'output["labels"]'not in body
    m=json.loads(take(B/'models/M1/config.json'));assert not m.get('output_router_logits',False)
    text=origin('logs/Mf1.log')
    for t in ('f_divergence_type=FDivergenceType.REVERSE_KL,','rpo_alpha=None,','use_weighting=False,','loss_type=sigmoid,','beta=0.1,','label_smoothing=0.0,','logging_nan_inf_filter=False,','logging_steps=1,','disable_dropout=True,','sync_ref_model=False,','reference_free=False,','gradient_accumulation_steps=4,','per_device_train_batch_size=1,','use_peft=False'):
        assert t.encode()in text,t
    raw=re.findall(rb"\{'loss': [^{}]+?'epoch': [^{}]+?\}",text)
    steps=final('checkpoint-123/trainer_state.json')['log_history']
    assert len(steps)==len(raw)==123
    for i,(line,row)in enumerate(zip(raw,steps,strict=True),1):
        d=ast.literal_eval(line.decode())
        assert all(row[k]==v for k,v in d.items()if k!='epoch') and i==row['step'] and round(row['epoch'],2)==d['epoch']
        assert row['rewards/accuracies']in (0,.25,.5,.75,1) and row['loss']>=0 and row['grad_norm']>=0
    assert steps[0]['loss']==.6914 and steps[0]['rewards/margins']==0
    return steps,check
def unique(order):
    a=next((B/'cache/ranks/rank-0/json/default-497ba8e75922c8c8').rglob('cache-1200e6b64452d4c3.arrow'))
    seal=load('sealed')
    data=take(a,seal['inputs'][str(a.relative_to(P))])
    with pa.ipc.open_stream(pa.BufferReader(data))as rd:
        tbl=rd.read_all().select(['prompt_input_ids','chosen_input_ids','rejected_input_ids'])
    raw=origin('data/iter1/D1/train.json').splitlines()
    def dig(txt):return sha(txt.encode())
    def simp(txt):return dig(' '.join(unicodedata.normalize('NFKC',txt).casefold().split()))
    def vector(row,col):return sha(np.array(tbl[col][row].as_py(),dtype='<i8').tobytes())
    seen=collections.defaultdict(set);before={}
    allcounts=collections.defaultdict(collections.Counter)
    hist=collections.defaultdict(collections.Counter);out=[]
    assert len(order)==3965
    for t in range(123):
        batch=[]
        for row in order[t*32:t*32+32]:
            assert row['step']==t+1
            d=json.loads(raw[row['j']]);q=d['prompt'];pos=row['processed']
            h=d['chosen'][-1]['content'];r=d['rejected'][-1]['content']
            ps,hs,rs=(vector(pos,col+'_input_ids') for col in ('prompt','chosen','rejected'))
            keys=dict(prompt=[dig(q)],canonical=[simp(q)],context=[ps],text_any=[dig(h),dig(r)],text_both=[(dig(h),dig(r))],
                role_H=[(ps,hs)],role_R=[(ps,rs)],both=[(ps,hs,rs)],context_answer=[(ps,hs),(ps,rs)])
            first={k:not any(y in seen[k]for y in xs)for k,xs in keys.items()}
            first['strict_all']=all(first.values())
            before[row['i']]=first
            batch.append(keys)
        for keys in batch:
            for k,xs in keys.items():
                hist[k].update(xs)
                seen[k].update(xs)
        for k in batch[0]:
            freq=collections.Counter(n for z in batch for n in z[k]);allcounts[k][t]=sum(c-1 for c in freq.values())
    return before,{k:dict(reused_within_step=sum(v.values()),distinct=len(hist[k]),events=sum(hist[k].values()),max_frequency=max(hist[k].values()))for k,v in allcounts.items()}
def exact(group):
    # Number of known positive reward comparisons from this subgroup of step members.
    n=lo=hi=0;blks=alltrue=0
    for k,m in group:
        n+=m;lo+=max(0,k+m-4);hi+=min(k,m);blks+=m>0;alltrue+=m if k==4 else 0
    return dict(n=n,low=lo,high=hi,covered_blocks=blks,locked_success=alltrue)
def lossfloor(loss,q):
    # 4 decimals and conservative extra rounding in the threshold. Integer arithmetic.
    return max(0,32-(32*(100000*F(str(loss))+5)//(100000*F(str(q)))))
def summarize(blocks):
    lengths=lambda v:collections.Counter(int(r[v])for r in blocks)
    cols=('h','r','margin','loss','H_tokens','R_tokens')
    return dict(steps=len(blocks),local=len(blocks)*4,k=sum(r['k']for r in blocks),
       k_hist=lengths('k'),k4=sum(r['k']==4 for r in blocks),r_below=sum(r['r']<0 for r in blocks),h_below=sum(r['h']<0 for r in blocks),
       both_below=sum(r['r']<r['h']<0 for r in blocks),r_below_and_k4=sum(r['r']<0 and r['k']==4 for r in blocks),
       positive_spread=sum(r['margin']>0 for r in blocks),mean={k:st.fmean(r[k]for r in blocks) for k in cols} if blocks else None,
       median={k:st.median(r[k]for r in blocks) for k in cols}if blocks else None,
       global_loss_lower_64=sum(r['L64']for r in blocks),global_loss_lower_60=sum(r['L60']for r in blocks),
       all_global=len(blocks)*32)
def main():
    steps,auth=code_path()
    seal=load('sealed');assert seal['route']=='CONSISTENT_RECONSTRUCTION_ONLY'
    order=json.loads(take(C/'schedule.json',seal['expected_order_digest']))
    seen,trace=unique(order)
    bits={r['i']:r for r in old('length','checks/pairs.json')}
    tags={r['i']:r for r in old('direction','checks/joined.json')}
    blocks=[];local=collections.defaultdict(list);globalstats=collections.defaultdict(list);allrows=[]
    for t,row in enumerate(steps,1):
        b=order[32*(t-1):32*t];assert len(b)==32
        assert all(r['step']==t and r['rank']==j%8 for j,r in enumerate(b))
        q=[v['i']for v in b]
        flags={k:[seen[i][k]for i in q]for k in seen[q[0]]}
        anc=[bits[i]['s']=='M0' for i in q]
        flags.update(M0=anc,Mi=[not x for x in anc],
             reviewed=[i in tags for i in q],reversal=[tags.get(i,{}).get('label')=='-'for i in q],
             support=[tags.get(i,{}).get('label')=='+'for i in q],strict=[bool(tags.get(i,{}).get('strict'))for i in q],
             double=[bool(tags.get(i,{}).get('repeated'))for i in q])
        k=int(row['rewards/accuracies']*4)
        part={s:sum(v[::8])for s,v in flags.items()}
        for s,m in part.items():local[s].append((k,m))
        limits={str(x):lossfloor(row['loss'],x)for x in (.64,.6)}
        for s,v in flags.items():globalstats[s].append((sum(v),limits))
        ex=[u for u in b if u['rank']==0];assert len(ex)==4
        out=dict(step=t,k=k,h=row['rewards/chosen'],r=row['rewards/rejected'],margin=row['rewards/margins'],loss=row['loss'],
            H_tokens=sum(u['H_tokens']for u in ex),R_tokens=sum(u['R_tokens'] for u in ex),
            M0=part['M0'],local=part,all_ranks={s:sum(v)for s,v in flags.items()},L64=limits['0.64'],L60=limits['0.6'])
        blocks.append(out)
        for pos,i in enumerate(q):
            if i in tags:
                allrows.append(dict(i=i,step=t,rank=pos%8,reviewed=True,first=seen[i],known=bool(pos%8==0 and k in (0,4)),
                    local_k=k if pos%8==0 else None,pre_margin_positive=k==4 if pos%8==0 and k in (0,4) else None))
    assert len(allrows)==139
    allk=summarize(blocks); groups={k:exact(v)for k,v in local.items()}
    glob={k:dict(n=sum(m for m,_ in v),bound_64=sum(max(0,w['0.64']+m-32)for m,w in v),
        bound_60=sum(max(0,w['0.6']+m-32)for m,w in v))for k,v in globalstats.items()}
    by_time=[summarize(blocks[i:i+41])for i in (0,41,82)]
    by_source=[summarize([b for b in blocks if b['M0']==j])for j in range(5)]
    out=dict(technical=auth,summary=allk,local_bounds=groups,global_loss_assumption_bounds=glob,seen=trace,
        thirds=by_time,by_past_count=by_source,logs_official=True,rank_assignment_reconstructed=True,observed_individual_ids=False,
        step_details=make('prestep-rows',blocks),links=make('prestep-139',allrows),pins=files,scripts=scripts('before.py'))
    print('all',allk);print('by_third',[(z['k'],z['k4'],z['both_below'],z['mean']['margin']) for z in by_time])
    print('M0_count',[(z['steps'],z['k'],z['k4'],z['mean']['margin']if z['mean']else None)for z in by_source])
    print('rank0',groups);print('global',glob)
    make('prestep',out)
if __name__=='__main__':main()
