import os,sys,time,re
from pathlib import Path
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S.parent/'src'));from common import *
mod=sys.argv[1].removeprefix('writer_');pin='7b23f8d51f2617080c72ef594808f58c9b218b0981e74e8a89d5061c648e463a'
folder=S/'raw'/mod;folder.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(E/'judge-visibility-probe-20261129/formal/src'))
from isolate import restrict
inv=S/'inputs'/(mod+'.json')
allow=['/usr','/lib','/lib64','/bin','/proc','/sys','/dev','/etc','/opt','/tmp',sys.prefix,os.path.realpath(sys.executable),PY.parents[1],BASE,F/'src',S/'src',inv,S/'protocol.json',F/'working',folder]
if mod=='Cal':allow.append(CAL)
abi=restrict(allow)
import torch
from transformers import AutoTokenizer,AutoModelForCausalLM
from transformers.cache_utils import DynamicCache
from safetensors.torch import save_file
assert sha(S/'protocol.json')==pin;spec=read(S/'protocol.json');assert sha(inv)==spec['inputs'][mod]['sha'];rows=read(inv)
torch.set_num_threads(1);torch.manual_seed(20261201);tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
m=AutoModelForCausalLM.from_pretrained(BASE,local_files_only=True,trust_remote_code=False,use_safetensors=True,device_map={'':'cuda:0'},torch_dtype=torch.bfloat16,attn_implementation='sdpa')
if mod=='Cal':
    from peft import PeftModel
    m=PeftModel.from_pretrained(m,CAL,is_trainable=False)
m.eval().requires_grad_(False);eos={151643,151645}
decode=lambda x:tok.decode(x,skip_special_tokens=False,clean_up_tokenization_spaces=False)
refkeys=[r['key'] for r in rows if r['family']=='G3Q'];assert len(refkeys)==32
@torch.inference_mode()
def run(r):
    key=r['key'];family=r['family'];rp=folder/(key+'.json');tp=folder/(key+'.safetensors')
    if rp.exists():
        old=read(rp);assert old['pin']==pin and (old['skipped'] or sha(tp)==old['tensor_sha']);return
    xi,mi,pos=r['xyz'];ext=r['ext'];cap=r['cap'];n=len(xi);assert pos==list(range(n))
    rec=dict(key=key,model=mod,pin=pin,lease=os.environ['RUN_LEASE'],started=time.time(),uuid=os.environ['CUDA_VISIBLE_DEVICES'],input_sha=spec['inputs'][mod]['sha'],skipped=False)
    if family in ('G3model','G3oracle'):
        seal=folder/'reference-seal.json';assert seal.exists();pr=r['parent'];prp=folder/(pr+'.json');parent=read(prp)
        assert sha(prp)==read(seal)['references'][pr];rec.update(parent_receipt_sha=sha(prp),seal_sha=sha(seal))
        ref=parent['field'] if family=='G3model' else r['oracle'];rec['reference_value']=ref
        if ref is None:rec.update(skipped=True,reason='unreadable_own_reference',ended=time.time());put(rp,rec);return
        prior='Expected: '+ref;vv=tok.encode(json.dumps(prior,ensure_ascii=False),add_special_tokens=False);j=mi.index(0)
        assert mi[j:j+128]==[0]*128 and len(vv)<=128
        xi[j:j+len(vv)]=vv;mi[j:j+len(vv)]=[1]*len(vv);rec['inserted_ids']=vv
    mask=torch.tensor([mi+[1]*(cap+len(ext))],device='cuda');abspos=torch.arange(n+cap+len(ext),device='cuda');cp=abspos[:n];x=torch.tensor([xi],device='cuda')
    kv=DynamicCache();ids=[];vs=[]
    for j in range(cap+len(ext)):
        with torch.autocast('cuda',dtype=torch.bfloat16,enabled=mod=='Cal'):
            ans=m(input_ids=x,attention_mask=mask[:,:n+j],position_ids=cp[None,:],cache_position=cp,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
        kv=ans.past_key_values;v=ans.logits[0,-1];top=int(v.argmax())
        if j>=len(ext):
            vs.append(v.detach().cpu().contiguous());ids.append(top)
            if top in eos or j+1==cap+len(ext):break
        token=ext[j] if j<len(ext) else top
        x=torch.tensor([[token]],device='cuda');cp=abspos[n+j:n+j+1]
    ended=ids[-1] in eos;txt=decode(ids[:-1] if ended else ids)
    field=None
    if family=='G3Q':
        occ=re.findall(r'(?:^|\n)Expected: ([+-]?[0-9]+)(?=\s*(?:\n|$))',txt)
        ma=re.search(r'(?:^|\n)Expected: ([+-]?[0-9]+)\s*\Z',txt)
        if ma and len(occ)==1 and ended and txt.count('Expected:')==1:field=ma[1]
    tmp=tp.with_suffix('.tmp');save_file({'logits':torch.stack(vs)},str(tmp));tmp.replace(tp)
    rec.update(ids=ids,field=field,text=txt,eos=ended,ext=ext,tensor_sha=sha(tp),ended=time.time(),peak_allocated=torch.cuda.max_memory_allocated(),peak_reserved=torch.cuda.max_memory_reserved())
    put(rp,rec)
start=time.time()
for i,r in enumerate(rows,1):
    run(r)
    if i==32:
        assert [a['key'] for a in rows[:32]]==refkeys
        seal=folder/'reference-seal.json';mapping={k:sha(folder/(k+'.json')) for k in refkeys}
        if seal.exists():assert mapping==read(seal)['references']
        else:put(seal,dict(references=mapping,committed=time.time(),pin=pin))
    if i%4==0 or i==len(rows):put(F/'working'/'worker-progress.json',dict(model='writer_'+mod,lease=os.environ['RUN_LEASE'],rows=i,total=len(rows),eta_seconds=(time.time()-start)*(len(rows)-i)/i,at=time.time()))
print('completed',mod,len(rows),flush=True)
