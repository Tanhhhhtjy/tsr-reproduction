"""Shared training kernels. The loader is reached only inside a live UUID lease."""
from pathlib import Path
import sys,math,random,contextlib
from fractions import Fraction
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
stage=sys.argv[1]
cuda_parent_guard()
p=protocol();uuid=os.environ['CUDA_VISIBLE_DEVICES']
bind=read(F/'checks/fit-inputs.json')
assert bind['files']==files(F/'inputs')
allow=[F/'inputs',F/'teacher',F/'smoke',F/'checks/fit-inputs.json']
if stage=='fit':allow.extend([F/'checkpoints',F/'steps',F/'checks/fit-admission.json'])
abi=sandbox(stage,allow)
import torch,numpy as np
from torch.nn import functional as nnf
from transformers import AutoModelForCausalLM
from peft import LoraConfig,get_peft_model,set_peft_model_state_dict
from safetensors.torch import load_file,save_file
from kl import self_kl
def progress(action,**kw):heartbeat(stage,action=action,**kw)
torch.set_num_threads(1);torch.use_deterministic_algorithms(True)
seed=p['fit']['seed'];random.seed(seed);np.random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
heartbeat(stage,action='load original Qwen');load_start=time.monotonic()
base=AutoModelForCausalLM.from_pretrained(BASE,local_files_only=True,trust_remote_code=False,use_safetensors=True,torch_dtype=torch.bfloat16,attn_implementation='sdpa',device_map={'':'cuda:0'})
base.config.use_cache=False;base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
model=get_peft_model(base,LoraConfig(target_modules=['q_proj','v_proj'],r=16,lora_alpha=32,lora_dropout=0,bias='none',task_type='CAUSAL_LM')).train()
params={n:v for n,v in model.named_parameters() if v.requires_grad}
frozen=[(v,v._version) for v in model.parameters() if not v.requires_grad]
assert len(params)==192 and sum(v.numel() for v in params.values())==12582912 and all(v.dtype==torch.float32 and any(x in n for x in ('.q_proj.','.v_proj.')) for n,v in params.items())
assert all(v.dtype==torch.bfloat16 for v,_ in frozen) and all(torch.count_nonzero(v)==0 for n,v in params.items() if 'lora_B' in n)
def sig(items):
    h=hashlib.sha256()
    for name,t in sorted(items):h.update(name.encode());h.update(t.detach().contiguous().reshape(-1).cpu().view(torch.uint8).numpy().tobytes())
    return h.hexdigest()
init=sig(params.items());assert init==p['model']['fresh_initial_cpu_trainable_hash'],init

load_seconds=time.monotonic()-load_start
inp=F/'inputs'
bt=read(inp/'bt.json');program=read(inp/'program.json');pairs=read(inp/'program-pairs.json')
blocks=read(inp/'blocks.json');plan=read(inp/'smoke-plan.json');dialogue=read(inp/'dialogue.json');score=read(inp/'score.json');coords=read(inp/'anchor-index.json')
coefs={k:float(Fraction(v)) for k,v in p['fit']['active_coefficients'].items()}
def arrays(prefix):
    return (np.memmap(inp/(prefix+'ids.bin'),dtype='<i4',mode='r'),np.memmap(inp/(prefix+'mask.bin'),dtype='u1',mode='r'))
human_arrays,program_arrays=arrays(''),arrays('program-')
def layout(key,source='human'):
    table,(ids,mask)=(bt,human_arrays) if source=='human' else (program,program_arrays)
    row=table[key];i=row['offset'];n=row['n'];pre=row['prefix']
    return ids[i:i+n].tolist()+pre,mask[i:i+n].tolist()+[1]*len(pre),list(range(n+len(pre)))
def proj(layout,keep):
    x,m,pos=layout
    assert len(x)==len(m)==len(pos)<=8192 and pos==list(range(len(x))) and keep>=1
    t=lambda a:torch.tensor(a,device='cuda',dtype=torch.long)
    with torch.autocast('cuda',torch.bfloat16):return model(input_ids=t(x)[None],attention_mask=t(m)[None],position_ids=t(pos)[None],use_cache=False,num_logits_to_keep=keep).logits[0]
def assistant(row):
    x=row['prefix']+row['target'][:-1]
    return proj((x,[1]*len(x),list(range(len(x)))),len(row['target']))
def kl_read(kind,key):
    if kind=='dialogue':return assistant(dialogue[key])
    s=score[key];a=coords[key];old=layout(key.split('/')[-1]);xyz=s['xyz'];i=s['logit_index'];d=a['native_digit_id']
    assert i==len(xyz[0])-1==a['KL_next_token_row']==a['BT_digit_row']+1 and list(xyz)==[old[0]+[d],old[1]+[1],old[2]+[len(old[0])]]
    return proj(xyz,1)
def anchor_file(kind,key):return F/'teacher'/(kind+'-'+key.split('/')[-1]+'.safetensors')
def anchor_binding(kind,key):
    row=dialogue[key] if kind=='dialogue' else score[key]
    return dict(kind=kind,id=key,protocol=PIN,raw_base=p['model']['base_manifest_sha256'],layout_sha=hashlib.sha256(json.dumps(row,sort_keys=True,separators=(',',':')).encode()).hexdigest(),index='assistant shift' if kind=='dialogue' else str(row['logit_index']),storage='native-lossless',coordinate_version='raw-native-dialogue/post-digit-v1')
def cache_all():
    rows=[]
    for kind,group in [('dialogue',dialogue),('score',score)]:
        for key in sorted(group):
            progress('teacher and initial student logits',kind=kind,done=len(rows),total=48)
            start=time.monotonic()
            with torch.no_grad():
                with model.disable_adapter():teacher=kl_read(kind,key)
                live=kl_read(kind,key)
                equal=torch.equal(teacher,live)
                value=float(self_kl(live,teacher))
            assert equal and value==0 and teacher.shape==(len(dialogue[key]['target']) if kind=='dialogue' else 1,152064)
            bind=anchor_binding(kind,key);file=anchor_file(kind,key);raw=teacher.cpu().contiguous()
            if file.exists():assert torch.equal(raw,load_file(str(file))['logits'])
            else:
                tmp=file.with_suffix('.tmp');save_file({'logits':raw},str(tmp),metadata=bind);tmp.replace(file)
            row=dict(binding=bind,file=file.name,dtype=str(raw.dtype),shape=list(raw.shape),sha256=sha(file),equal=equal,KL=value,seconds=time.monotonic()-start)
            row['teacher_bytes']=hashlib.sha256(raw.view(torch.uint8).numpy().tobytes()).hexdigest()
            row['live_bytes']=hashlib.sha256(live.detach().cpu().contiguous().view(torch.uint8).numpy().tobytes()).hexdigest()
            assert row['teacher_bytes']==row['live_bytes']
            if kind=='score':row.update(BT_row=coords[key]['BT_digit_row'],KL_row=score[key]['logit_index'],digit=coords[key]['native_digit_id'])
            rows.append(row);write(F/'smoke/anchor-progress.json',rows)
    write(F/'teacher/index.json',dict(protocol=PIN,init=init,device=uuid,rows=rows,model_load_s=load_seconds,landlock_abi=abi))
if stage=='anchors':cache_all()
