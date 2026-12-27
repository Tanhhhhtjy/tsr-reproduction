"""Read trusted local pins, native-token receipts and D comparisons; no model instantiation."""
import sys,os,platform,time,statistics,collections,subprocess
from importlib.metadata import version
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import *
import numpy as np
from safetensors import safe_open
from transformers import AutoTokenizer
from design import distribution,reproducible_seed
def main():
    assert os.environ['CUDA_VISIBLE_DEVICES']==''
    ancestor=load(SELF/'evidence/static.json');arch=load(A/'evidence-index.json')['sha256'];outpins={}
    def require(p,expected=None):
        actual=sha(p);assert expected is None or actual==expected,p
        return str(p),actual
    def archived(p):
        p=Path(p);outpins.update([require(A/p,arch[str(p)])])
    def pin(p,expected=None):outpins.update([require(p,expected)])
    files=[(Path(k),v) for k,v in ancestor['asset_hashes'].items() if Path(k).parent==MODEL]
    with ThreadPoolExecutor(4) as ex:outpins.update(ex.map(lambda kv:require(*kv),files))
    assert sum(p.suffix=='.safetensors' for p,_ in files)==8
    for n in ['README.md','merges.txt','vocab.json']:pin(MODEL/n)
    p=load(SELF/'protocol-draft.json');pin(SELF/'protocol-draft.json','5470e8fde4aab6f23e8eae0673e312f194d884e61fc73231adaab07f5a9d822a')
    pin(ENG.parent/'analysis/judge-qwen-self-20261130/safety-amendment.json','cb241fc9ac55b4c3065f888220cb77cbbf13d7c871f4763743ae19ecb581fbee')
    for path in [DEC,A/'evidence-index.json',SINGLE/'amended/audit/verification.json',ENG.parent/'analysis/judge-singlecal-20261129/safety-amendment.json']:pin(path)
    for rel in ['evidence/public-index.json','evidence/scorer-only.json','evidence/self-prompts.json','evidence/input-layouts.json','src/design.py','../judge-visibility-probe-20261129/src/interface.py']:
        pin((SELF/rel).resolve(),p['bindings'][rel])
    au=load(SINGLE/'amended/audit/verification.json')
    for n in ['masked-schedule','exclusions']:pin(SINGLE/'amended/audit'/(n+'.json'),au['file_hashes'][n])
    pin(SINGLE/'amended/audit/independent-exclusions.json',au['identical_file_sha256'])
    sca=load(SINGLE/'preflight/assets.json')
    for f,key in [(B/'sources/preference.jsonl.gz','preference_sha256'),(B/'schedule.json','B1_schedule_sha256'),(SINGLE/'locks/candidates.json','candidate_manifest_sha256')]:pin(f,sca[key])
    pin(ENG/'judge-continuous-20261123/phase2/checks/weights.json',sca['sources']['l2_weights']['sha256'])
    pins_to_use=['summary.json','verification/raw-verification.json','verification/independent-route.json','verification/amended-static.json','audit/exclusions.json','audit/verification.json','metrics/Qwen-D-pairs.json','metrics/Qwen-D-pool.json','verification/Qwen-reconstructed.json','inputs/ids.json','inputs/Qwen-layouts.json','src/run_model.py','resource-ledger.json']
    for rel in pins_to_use:archived(rel)
    cfg=load(MODEL/'config.json');wm=load(MODEL/'model.safetensors.index.json')['weight_map']
    shapes={}
    for fname in sorted(set(wm.values())):
        with safe_open(MODEL/fname,framework='pt',device='cpu') as f:
            for key in f.keys():
                if key.endswith(('q_proj.weight','v_proj.weight')):
                    shapes[key]=f.get_slice(key).get_shape()
    assert len(shapes)==96 and len(set(wm.values()))==8
    params=sum(16*sum(shape) for shape in shapes.values())
    tok=AutoTokenizer.from_pretrained(MODEL,trust_remote_code=False,local_files_only=True)
    assert [tok.encode(str(d),add_special_tokens=False) for d in range(6)]==[[d] for d in range(15,21)]
    freeze=load(SELF/'evidence/self-prompts.json');items=[];genpin={};counts=collections.Counter()
    for q in freeze:
        mid=q['id'];base=Path('raw/Qwen/unique')/mid/'generation';loc=A/base
        for k in ['receipt.json','logits.safetensors']:archived(base/k)
        g=load(loc/'receipt.json');assert g['binding']==sha(SELF/'protocol-draft.json') and g['amendment']==load(A/'summary.json')['safety_amendment'] and g['id']==mid and g['kind']=='unique'
        pref=tok.apply_chat_template([{'role':'system','content':'You are a helpful assistant.'},{'role':'user','content':q['question']}],tokenize=True,add_generation_prompt=True)
        assert vec(pref)==g['input_sha256'] and len(pref)==g['input_tokens'] and g['logits_sha256']==sha(loc/'logits.safetensors') and len(g['slots'])==7
        for j,u in enumerate(g['slots']):
            ids=u['output_ids'];end=ids[-1] in (151643,151645)
            assert u['slot']==j and u['seed']==q['seeds'][j]==reproducible_seed(20261130,'sample',mid,j)
            assert u['eos']==end and (end or len(ids)==1024) and not set(ids[:-1])&{151643,151645} and 1<=len(ids)<=1024
            assert tok.decode(ids[:-1] if end else ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)==u['text']
            key=f'{mid}/{j}';genpin[key]=u
            items.append(dict(key=key,receipt=str(base/'receipt.json'),slot=j,raw_receipt_sha256=arch[str(base/'receipt.json')],question_sha256=hashstr(q['question']),target_text_sha256=hashstr(u['text']),input_id_hash=vec(pref),assistant_id_hash=vec(ids),prompt_tokens=len(pref),targets=len(ids),native_eos=end))
    assert len(genpin)==112 and len(freeze)==16
    put(E/'replay-index.json',items)
    keys=[v['key'] for v in items];sched=[];blocks=load(SINGLE/'amended/audit/masked-schedule.json')
    for cycle in range(12):
        order=sorted(keys,key=lambda k:(hashstr(f'20261130|Qwen-KL|{cycle}|{k}'),k))
        for key in order:
            if len(sched)==1277:break
            b=blocks[len(sched)];sched.append(dict(step=b['step'],legacy_replay_position=b['replay_position'],key=key));counts[key]+=1
    assert len(sched)==1277 and collections.Counter(counts.values())=={11:67,12:45}
    put(E/'replay-schedule.json',sched)
    recon=load(A/'verification/Qwen-reconstructed.json');pairs=load(A/'metrics/Qwen-D-pairs.json');arms=load(A/'summary.json')['arms']['Qwen-D'];oldpool=load(A/'metrics/Qwen-D-pool.json')
    publicids=load(A/'inputs/ids.json');ex={q['id'] for q in load(A/'audit/exclusions.json')};assert set(publicids).isdisjoint(ex) and len(publicids)==291
    lookup={};timer=[];peaks=[];maxerr=0
    for x in recon:
        if x['arm']!='D':continue
        i=x['id'];j=x['slot'];sub=x['dataset']
        pp=Path('raw/Qwen/unique')/i/('D'+str(j));archived(pp/'receipt.json');archived(pp/'logits.safetensors')
        rr=load(A/pp/'receipt.json');assert rr['target_sha256']==x['target_hash'] and sha(A/pp/'receipt.json')==x['receipt_hash'] and rr['logits_sha256']==x['tensor_hash']
        mark=natural(tok,rr['output_ids'])
        assert (mark is None)==(x['raw_mark'] is None)
        sc=None
        if mark is not None:
            with safe_open(A/pp/'logits.safetensors',framework='pt',device='cpu') as f:
                zz=f.get_tensor('score_'+str(mark['index'])).double().numpy();sc,z,_=distribution(zz)
            assert mark['index']==x['score']['at'] and mark['digit_id']==15+x['score']['digit'] and np.argmax(zz)==mark['digit_id']
            err=max(abs(sc-x['score']['s']),abs(z-x['score']['Z']));maxerr=max(maxerr,err);assert err<=1e-12
        lookup[i,j]=sc;peaks.append(rr['peak_reserved'])
        if sub=='public':timer.append((rr['seconds'],len(rr['output_ids']),rr['input_tokens']))
        if sub=='pool':assert x['target_hash']==hashstr(genpin[f'{i}/{j}']['text'])
    assert len(lookup)==694 and len(timer)==574
    truth={r['id']:r for r in load(SELF/'evidence/scorer-only.json')}
    for x in pairs['public']+pairs['mechanical']:
        i=x['id'];ss=[lookup[i,j] for j in range(2)]
        pick=None if None in ss or ss[0]==ss[1] else int(ss[1]>ss[0]);assert pick==x['pred'] and (pick==truth[i]['winner_slot0'])==x['correct']
    assert set(x['id'] for x in pairs['public']+pairs['mechanical'])==set(publicids)
    for v in oldpool['slots']:assert lookup[v['id'],v['slot']]==v['score'] and hashstr(genpin[f"{v['id']}/{v['slot']}"]['text'])==v['text_sha256']
    maxrep=max(items,key=lambda x:x['targets']+x['prompt_tokens']);bykey={r['key']:r for r in items}
    a800=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,name,memory.total,memory.free','--format=csv,noheader,nounits'],text=True).splitlines()
    free= [v.split(', ')[1] for v in a800 if 'A800' in v and int(v.split(', ')[-1])>=38500]
    sysenv=dict(python=platform.python_version(),packages={k:version(k) for k in ('torch','peft','transformers','safetensors','tokenizers','numpy','accelerate')},python_path=sys.executable,A800_inventory_only=a800,free_uuid_snapshot=free,training_memory_unverified=True)
    put(E/'pins.json',outpins)
    put(E/'assets.json',dict(env=sysenv,model_revision=p['models']['Qwen']['revision'],model_name=p['models']['Qwen']['repo'],base_weight_bytes=sum((MODEL/n).stat().st_size for n in set(wm.values())),num_layers=cfg['num_hidden_layers'],lora_trainables=params,lora_tensors=2*len(shapes),q_v_shapes=sorted(set(tuple(v) for v in shapes.values())),vocab=cfg['vocab_size'],max_context=cfg['max_position_embeddings'],digit_ids=list(range(15,21)),eos=[151645,151643],chat_sha256=hashstr(tok.chat_template),previous_peak_reserved_gib=max(peaks)/2**30,baseline_raw=694,baseline_max_scalar_error=maxerr,public_D_mean_seconds=statistics.mean(v[0] for v in timer),public_D_mean_generated_tokens=statistics.mean(v[1] for v in timer),public_D_mean_physical_tokens=statistics.mean(v[2] for v in timer),public_anchor_gate_inputs=arms['gate_inputs'],replay_unique=112,replay_eos=sum(x['native_eos'] for x in items),replay_capped=sum(not x['native_eos'] for x in items),unique_assistant_tokens=sum(x['targets'] for x in items),total_KL_target_tokens=sum(bykey[b['key']]['targets'] for b in sched),max_replay=maxrep,pinned_files=len(outpins),cpu_only=True,gpu_leases=0,api_calls=0,forwards=0,formal_fits=0))
if __name__=='__main__':main()
