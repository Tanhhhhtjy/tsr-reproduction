"""Local single-card training. SFT for a temporary model, paired DPO for the downstream student."""
import argparse,os,time,random
from common import *
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('train',type=Path);ap.add_argument('out',type=Path);ap.add_argument('model',choices=['M1','Mf1'])
    ap.add_argument('--loss',choices=['sft','dpo'],default='sft')
    ap.add_argument('--lr',type=float,default=0.00012)
    ap.add_argument('--batch',type=int,default=8)
    ap.add_argument('--rank',type=int,default=16)
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--epochs',type=int,default=1)
    a=ap.parse_args()
    assert not a.out.exists()
    from one_gpu import prepare
    torch=prepare()
    torch.set_grad_enabled(True)
    import torch.nn.functional as F
    import transformers,peft
    from transformers import AutoTokenizer,AutoModelForCausalLM,get_cosine_schedule_with_warmup
    from peft import LoraConfig,get_peft_model,TaskType
    start=time.monotonic()
    torch.manual_seed(a.seed)
    torch.cuda.manual_seed_all(a.seed)
    model_dir=os.environ['TSR_HOME']+'/models/'+a.model
    tok=AutoTokenizer.from_pretrained(model_dir,local_files_only=True)
    data=lines(a.train)
    assert len(data)>0 and len(set(z['uid'] for z in data))==len(data)
    def tokens(z):
        ctx=[dict(role='system',content=SYSTEM),dict(role='user',content=z['user'])]
        chat=tok.apply_chat_template(ctx,tokenize=False,add_generation_prompt=True)
        ids=tok.encode(chat)
        parts=[]
        for field in (['positive','negative'] if a.loss=='dpo' else ['positive']):
            ans=z[field].strip()
            assert tok.eos_token not in ans
            # Preserve the inference prefix exactly. The template also emits a newline AFTER EOS.
            complete=tok.apply_chat_template(ctx+[dict(role='assistant',content=ans)],tokenize=False,add_generation_prompt=False)
            assert complete.rstrip()==chat+ans+tok.eos_token
            full=ids+tok.encode(ans,add_special_tokens=False)+[tok.eos_token_id]
            assert tok.decode(full[len(ids):-1],clean_up_tokenization_spaces=False)==ans
            assert full[:len(ids)]==ids and full[-1]==tok.eos_token_id and len(ids)<len(full)<=1536
            parts.append((full,len(ids)))
        return parts
    dataset=[tokens(r) for r in data]
    print('Sources',len(dataset),'max',max(len(seq) for e in dataset for seq,_ in e),flush=True)
    raw=AutoModelForCausalLM.from_pretrained(model_dir,local_files_only=True,torch_dtype=torch.bfloat16,
          attn_implementation='flash_attention_2',device_map={'':0},low_cpu_mem_usage=True)
    raw.config.use_cache=False
    cfg=LoraConfig(task_type=TaskType.CAUSAL_LM,r=a.rank,lora_alpha=2*a.rank,lora_dropout=0.0,bias='none',
                   target_modules=['q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj'])
    model=get_peft_model(raw,cfg)
    trainable=[v for v in model.parameters() if v.requires_grad]
    assert len(trainable)==32*7*2 and all(x.dtype==torch.float32 for x in trainable)
    model.print_trainable_parameters()
    opt=torch.optim.AdamW(trainable,lr=a.lr,weight_decay=0.,betas=(.9,.999),fused=True)
    total=a.epochs*math.ceil(len(dataset)/a.batch)
    sched=get_cosine_schedule_with_warmup(opt,math.ceil(total*.1),total)
    weights=[float(z.get('weight',1)) for z in data];avg=sum(weights)/len(weights)
    def logprobs(ids):
        # Sum answer-token log probabilities in FP32. Prompt and padding never contribute.
        parts=[pair for i in ids for pair in dataset[i]]
        n=len(parts);length=max(len(seq) for seq,_ in parts)
        x=torch.tensor([seq+[tok.pad_token_id]*(length-len(seq)) for seq,_ in parts],device='cuda')
        lens=torch.tensor([len(seq) for seq,_ in parts],device='cuda')[:,None]
        pre=torch.tensor([prefix for _,prefix in parts],device='cuda')[:,None]
        pos=torch.arange(length,device='cuda')[None,:]
        valid=pos<lens;labels=(pos>=pre)&valid
        h=raw.model(input_ids=x,attention_mask=valid.long(),use_cache=False,return_dict=True).last_hidden_state
        hidden=h[:,:-1][labels[:,1:]]
        tgt=x[labels]
        logits=raw.lm_head(hidden)
        nll=F.cross_entropy(logits.float(),tgt,reduction='none')
        seq_row=torch.arange(n,device='cuda')[:,None].expand_as(x)[labels]
        sums=torch.zeros(n,dtype=nll.dtype,device='cuda').index_add(0,seq_row,nll)
        return -sums,labels.sum(1)
    history=[];rng=random.Random(a.seed)
    model.train()
    start_train=time.monotonic()
    for epoch in range(a.epochs):
        index=list(range(len(data)));rng.shuffle(index)
        for pos in range(0,len(data),a.batch):
            group=index[pos:pos+a.batch]
            opt.zero_grad(set_to_none=True)
            if a.loss=='dpo':
                with torch.no_grad(),model.disable_adapter():
                    ref,_=logprobs(group)
            score,n=logprobs(group)
            w=torch.tensor([weights[i]/avg for i in group],device='cuda')
            if a.loss=='sft':
                loss=(-score/n*w).mean()
            else:
                diff=(score-ref).reshape(-1,2)
                margin=.1*(diff[:,0]-diff[:,1])
                loss=(-F.logsigmoid(margin)*w).mean()
                if not history:assert abs(loss.item()-math.log(2))<.005,(loss.item(),ref,score)
            assert torch.isfinite(loss).item()
            loss.backward()
            size=torch.nn.utils.clip_grad_norm_(trainable,1.,error_if_nonfinite=True).item()
            lr=opt.param_groups[0]['lr']
            opt.step();sched.step()
            history.append(dict(step=len(history)+1,epoch=epoch,loss=loss.item(),lr=lr,grad_norm=size,
                samples=len(group),supervised_tokens=int(n.sum().item()),elapsed_s=time.monotonic()-start_train))
            if len(history)%5==1 or len(history)==total: print(history[-1],flush=True)
    assert len(history)==total
    model.save_pretrained(a.out,safe_serialization=True,save_embedding_layers=False)
    elapsed=time.monotonic()-start_train
    output=a.out/'adapter_model.safetensors'
    save(a.out/'receipt.json',dict(base=a.model,data=a.train.name,loss=a.loss,lr=a.lr,batch=a.batch,rank=a.rank,
         seed=a.seed,epochs=a.epochs,params=sum(t.numel() for t in trainable),steps=total,n=len(dataset),
         train_sha=fh(a.train),adapter_sha=fh(output),script=fh(__file__),peft=peft.__version__,torch=torch.__version__,
         transformers=transformers.__version__,history=history,load_s=start_train-start,train_s=elapsed,
         peak_MiB=round(torch.cuda.max_memory_allocated()/2**20),device=int(os.environ['TSR_PHYSICAL_INDEX'])))
    print('SAVED',a.out,elapsed)
if __name__=='__main__':main()
