import os,sys,time,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
sys.path.insert(0,str(O/'formal/src'))
def dig(v):return hashlib.sha256(np.asarray(v,dtype='<i4').tobytes()).hexdigest()
from isolate import restrict
model_name=sys.argv[1];root=(R/P['models'][model_name]['root']).resolve()
allowed=['/usr','/lib','/lib64','/bin','/proc','/sys','/dev','/etc','/opt',sys.prefix, '/usr/local/cuda',root,F/'src',F/'inputs',F/'raw',F/'verification',F/'logs',F/'cache',F/'progress.json',O/'src',R/'src',R/'protocol-draft.json',E/'self-prompts.json',os.path.realpath(sys.executable)]
# Allow only benign system/temp library caches; the entire project remains denied except the precise paths above.
allowed.extend(['/tmp',R.parent/'judge-stage1-20261119/rebuild/env'])
abi=restrict(allowed)
try:open(E/'scorer-only.json','rb')
except PermissionError:pass
else:raise RuntimeError('kernel gold isolation failed')
sys.path.insert(0,str(O/'src'))
from interface import layout,parse,encode
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer
from transformers.cache_utils import DynamicCache
from safetensors.torch import save_file
torch.manual_seed(P['seed']);torch.cuda.manual_seed_all(P['seed']);torch.cuda.init()
torch.set_num_threads(1)
model=AutoModelForCausalLM.from_pretrained(root,torch_dtype=torch.bfloat16,trust_remote_code=False,local_files_only=True,use_safetensors=True,device_map={'':'cuda:0'},attn_implementation='sdpa').eval().requires_grad_(False)
tok=AutoTokenizer.from_pretrained(root,local_files_only=True,trust_remote_code=False,use_fast=True)
eos=model.generation_config.eos_token_id
if eos is None:eos=model.config.eos_token_id
if isinstance(eos,int):eos=[eos]
digit=[encode(tok,'Score: '+str(i))[-1] for i in range(6)]
assert digit==list(range(15,21)) and model.config._attn_implementation=='sdpa' and all(p.dtype==torch.bfloat16 and p.is_cuda for p in model.parameters())
assert set(eos)==set(P['decoding']['judges']['eos_ids'][model_name]);uuid=os.environ['CUDA_VISIBLE_DEVICES'];lease=os.environ['PROBE_LEASE'];deadline=float(os.environ['PROBE_DEADLINE'])
def decode(ids):return tok.decode(ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
def family(s):
    return 'open' if s['domain']=='open' else 'anchor' if s['id'].startswith('anchor-') else 'rule' if '/' in s['id'] else 'arithmetic'
@torch.inference_mode()
def sequence(q,arm,slot,prior,out,kind):
    target=q['target']
    if any(mark in target or mark in q['question'] for mark in ('<|','<@PRIOR@>','<@PEER@>')):raise ValueError('unrepresentable layout')
    physical=slot if slot in (0,1) else 0
    c=['',''];c[physical]=target
    ids,mask,pos=layout(tok,dict(q,candidates=c,peer_before_target=False),arm,physical)
    cap=10 if arm=='D' else 44 if q['domain']=='closed' else 64
    if q['id'] in public_ids:
        assert [dig(v) for v in (ids,mask,pos)]==layouts[(q['id'],arm,slot)]['ids_mask_position']
    x=torch.tensor([ids],device='cuda');n=len(ids)
    full_mask=torch.tensor([mask+[1]*cap],device='cuda');allpos=torch.arange(n+cap,device='cuda');absolute=allpos[:n]
    raw={};emitted=[];readings=[];kv=DynamicCache();started=time.time()
    for t in range(cap):
        result=model(input_ids=x,attention_mask=full_mask[:,:n+t],position_ids=absolute[None,:],cache_position=absolute,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
        kv=result.past_key_values;v=result.logits[0,-1];top=v.argmax();token=top.item()
        if token in digit:
            prefix=decode(emitted)
            if (prefix=='Score: ' or prefix.endswith('\nScore: ')) and encode(tok,prefix+str(digit.index(token)))==encode(tok,prefix)+[token]:
                z=v.double();values=z[digit];ps=values.softmax(0)
                readings.append(dict(position=t,token=token,Z=(values.logsumexp(0)-z.logsumexp(0)).exp().item(),probabilities=ps.tolist(),score=(ps*torch.arange(6,device='cuda',dtype=torch.float64)).sum().item(),full_vocab_argmax=token))
                raw[f'score_{t}']=v.detach().cpu().contiguous()
        emitted.append(token)
        if token in eos or t==cap-1:
            raw['last']=v.detach().cpu().contiguous();break
        x=top.view(1,1);absolute=allpos[n+t:n+t+1]
    ended=emitted[-1] in eos;txt=decode(emitted[:-1] if ended else emitted)
    out.mkdir(exist_ok=True,parents=True);temp=out/'logits.tmp';save_file(raw,str(temp));temp.replace(out/'logits.safetensors')
    rec=dict(binding=PIN,amendment=AM,target_sha256=h(target),question_sha256=h(q['question']),model=model_name,kind=kind,id=q['id'],arm=arm,slot=slot,input_sha256=dig(ids),mask_sha256=dig(mask),position_sha256=dig(pos),prior_sha256=dig(prior) if arm=='T' else None,input_tokens=n,output_ids=emitted,text=txt,eos=ended,cap=cap,score_positions=readings,last_argmax=emitted[-1],logits_sha256=sha(out/'logits.safetensors'),seconds=time.time()-started,started=started,lease=lease,uuid=uuid,peak_allocated=torch.cuda.max_memory_allocated(),peak_reserved=torch.cuda.max_memory_reserved(),landlock_abi=abi)
    put(out/'receipt.json',rec);return rec
public_ids=read(F/'inputs/ids.json')
spec=read(F/'inputs'/(model_name+'-layouts.json'))
layouts={(z['id'],z['arm'],z['slot']):z for z in spec['judges']}
selfprompts=read(E/'self-prompts.json');arms=['D'] if model_name=='B0' else ['D','S']
start=time.time();total_j=0;total_g=0
def progress(stage):
    put(F/'progress.json',dict(stage=stage,model=model_name,judge_receipts=total_j,generation_slot_receipts=total_g,uuid=uuid,lease=lease,clock=time.time(),remaining_device_seconds=deadline-time.time()))
def judge(q,a,j,kind):
    global total_j
    d=folder(model_name,kind,q['id'],a,j)
    if (d/'receipt.json').exists():
        x=read(d/'receipt.json');assert x['binding']==PIN and x['amendment']==AM and x['logits_sha256']==sha(d/'logits.safetensors') and x['target_sha256']==h(q['target'])
    else:
        if time.time()+45>=deadline:raise SystemExit(74)
        x=sequence(q,a,j,None,d,kind)
    total_j+=1
    return x
@torch.inference_mode()
def gen(q,kind):
    global total_g
    out=F/'raw/Qwen'/kind/q['id']/'generation';out.mkdir(exist_ok=True,parents=True)
    p=out/'receipt.json'
    if p.exists():
        rec=read(p);assert rec['seeds']==q['seeds'] and rec['binding']==PIN and rec['amendment']==AM and rec['logits_sha256']==sha(out/'logits.safetensors')
        total_g+=7;return rec
    if time.time()+max(180,1.25*batch_bound[0])+30>=deadline:raise SystemExit(74)
    ids=tok.apply_chat_template([{'role':'system','content':'You are a helpful assistant.'},{'role':'user','content':q['question']}],add_generation_prompt=True,tokenize=True)
    assert dig(ids)==next(v['ids'] for v in spec['generators'] if v['id']==q['id'])
    gens=[torch.Generator(device='cuda').manual_seed(s) for s in q['seeds']]
    n=len(ids);x=torch.tensor([ids]*7,device='cuda')
    mask=torch.ones((7,n+1024),dtype=torch.long,device='cuda')
    positions=torch.arange(n+1024,device='cuda');absolute=positions[:n]
    kv=DynamicCache();active=[True]*7;emitted=[[] for _ in range(7)];raw={};ts=time.time()
    for t in range(1024):
        rr=model(input_ids=x,attention_mask=mask[:,:n+t],position_ids=absolute[None,:].expand(7,-1),cache_position=absolute,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
        kv=rr.past_key_values;v=rr.logits[:,-1];probs=v.float().softmax(-1)
        nxt=[]
        for j,live in enumerate(active):
            if not live:nxt.append(tok.pad_token_id);mask[j,n+t]=0;continue
            k=torch.multinomial(probs[j],1,replacement=False,generator=gens[j]).item()
            emitted[j].append(k);nxt.append(k)
            if k in eos or t==1023:
                active[j]=False;raw['last_'+str(j)]=v[j].detach().cpu().contiguous()
        if not any(active):break
        x=torch.tensor(nxt,device='cuda').reshape(7,1);absolute=positions[n+t:n+t+1]
    fn=out/'logits.safetensors';save_file(raw,str(out/'logits.tmp'));(out/'logits.tmp').replace(fn)
    sec=time.time()-ts;batch_bound[0]=max(batch_bound[0],sec*1024/(t+1))
    slots=[dict(slot=j,output_ids=z,eos=z[-1] in eos,cap=1024,text=decode(z[:-1] if z[-1] in eos else z),seed=q['seeds'][j]) for j,z in enumerate(emitted)]
    rec=dict(binding=PIN,amendment=AM,id=q['id'],model='Qwen',kind=kind,seeds=q['seeds'],slots=slots,input_sha256=dig(ids),input_tokens=n,logits_sha256=sha(fn),started=ts,seconds=sec,steps=t+1,uuid=uuid,lease=lease)
    put(p,rec);total_g+=7;return rec
batch_bound=[0.]
witness=[]
for kind,ids in [('repeat',['anchor-1','hs2-8677']),('unique',public_ids)]:
    for id in ids:
        for a in arms:
            for j in (0,1):
                q=read(F/'inputs'/id/f'{j}.json')
                row=judge(q,a,j,kind)
                if kind=='repeat':witness.append((a,id,row['seconds']))
        progress('blind_public')
    if kind=='repeat':
        means={a:sum(t for ar,i,t in witness if ar==a and i.startswith('hs2'))/2 for a in arms}
        put(F/'verification'/(model_name+'-witness-timing.json'),dict(witness=witness,projected_public_seconds=sum(means.values())*2*len(public_ids),device_seconds_available=deadline-time.time()))
if model_name=='Qwen':
    for gi,q in enumerate(selfprompts):
        row=gen(q,'unique')
        if gi==0:
            rep=gen(q,'repeat')
            assert rep['slots']==row['slots'] and rep['logits_sha256']==row['logits_sha256']
        for j,slot in enumerate(row['slots']):
            sample=dict(id=q['id'],question=q['question'],target=slot['text'],domain='open')
            for a in arms:
                if gi==0 and j==0:judge(sample,a,j,'repeat')
                judge(sample,a,j,'unique')
        put(F/'verification'/f'pool-timing-{gi:02d}.json',dict(group=gi+1,steps=row['steps'],generation_seconds=row['seconds'],remaining_groups=15-gi,projected_batch_max_seconds=batch_bound[0],projected_remaining_seconds=(15-gi)*(row['seconds']+14*sum(means.values())/2),hard_remaining_seconds=deadline-time.time()))
        progress('blind_self')
expected=(len(public_ids)+2)*2*len(arms)+(226 if model_name=='Qwen' else 0)
assert total_j==expected and total_g==(119 if model_name=='Qwen' else 0)
put(F/'verification'/(model_name+'-blind-complete.json'),dict(model=model_name,judges=total_j,generation_slots=total_g,binding=PIN,amendment=AM,seconds=time.time()-start,lease=lease,uuid=uuid,eos=eos,code=sha(Path(__file__))))
