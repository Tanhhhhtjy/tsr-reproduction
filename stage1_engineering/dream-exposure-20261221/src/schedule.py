"""Reconstruct training positions without running the model or exposing raw content."""
import io,sys,re,random,math,statistics,hashlib,collections,inspect
from pathlib import Path
import numpy as np,pyarrow as pa,pyarrow.compute as pac
import torch,accelerate,importlib.metadata
from torch.utils.data import DataLoader,RandomSampler,BatchSampler
from accelerate.data_loader import SeedableRandomSampler,BatchSamplerShard
from scipy.stats import rankdata
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
def audit():
    env=json.loads(take(ROOT/'environment-receipt.json'))
    names=['torch','numpy','transformers','accelerate','datasets','trl','scipy']
    versions={k:importlib.metadata.version(k)for k in names}
    assert all(versions[k].split('+')[0]==env['versions'][k].split('+')[0]for k in names)
    assert torch.__version__==env['torch_runtime'] and not torch.cuda.is_initialized()
    align=ROOT/'src/frozen/third_party/TSR/alignment-handbook'
    checks={
       align/'scripts/run_dpo.py':['get_datasets(','random.sample(range(len(raw_datasets["train"])), 3)','DPOTrainer.tokenize_row = staticmethod(_tokenize_row_with_bos)'],
       align/'src/alignment/data.py':['shuffle: bool = True','concatenate_datasets(train_subsets).shuffle(seed=42)'],
       LIB/'transformers/trainer.py':['return RandomSampler(self.train_dataset)','dataloader_params["drop_last"] = self.args.dataloader_drop_last','num_update_steps_per_epoch = len_dataloader // args.gradient_accumulation_steps','epoch_dataloader.set_epoch(epoch)','dataloader_config.data_seed = self.args.data_seed'],
       Path(inspect.getfile(SeedableRandomSampler)):['self.epoch + self.initial_seed','self.generator.manual_seed(seed)','idx % self.num_processes == self.process_index','isinstance(sampler, RandomSampler) and use_seedable_sampler','if not self.drop_last and len(initial_data) > 0'],
       Path(inspect.getfile(RandomSampler)):['torch.randperm(n, generator=generator)'],
       LIB/'trl/trainer/dpo_trainer.py':['all_logps = per_token_logps.sum(-1)','metrics[f"{prefix}logps/chosen"] = model_output["chosen_logps"].detach().mean().cpu()','logs[key] = torch.tensor(metrics).mean().item()'],
    }
    located={}
    for f,patterns in checks.items():
        s=take(f).decode().splitlines(); lines=[]
        for p in patterns:lines.append(next(j for j,t in enumerate(s,1) if p in t))
        located[f.name]=lines
    cfg=origin('configs/Mf1.yaml').decode()
    status=json.loads(origin('logs/Mf1.json'))
    text=origin('logs/Mf1.log')
    for needle in ('dataloader_drop_last: true','per_device_train_batch_size: 1','gradient_accumulation_steps: 4','data_seed: 42','num_train_epochs: 1','beta: 0.1'):assert needle in cfg
    for needle in ('Decontaminated 0 (0.00%)','Total optimization steps = 123','Num examples = 3,965','group_by_length=False','data_seed=42,','dataloader_drop_last=True,',"'split_batches': False","'use_seedable_sampler': True",'Total train batch size (w. parallel, distributed & accumulation) = 32'):
        assert needle.encode() in text
    assert status['argv'][status['argv'].index('--num_processes')+1]=='8'
    s=final('trainer_state.json');c=final('checkpoint-123/trainer_state.json')
    assert s['global_step']==s['max_steps']==c['global_step']==123 and s['is_world_process_zero'] and s['is_local_process_zero'] and s['num_train_epochs']==s['train_batch_size']==1
    assert s['log_history'][:-1]==c['log_history'] and len(c['log_history'])==123
    assert all(i==q['step'] and abs(q['epoch']-i*4/495)<1e-12 for i,q in enumerate(c['log_history'],1))
    return text,c['log_history'],dict(versions=versions,pyarrow=pa.__version__,torch=torch.__version__,stage=status['stage'],run=status['run_id'],log_steps=123,recorded_fraction=s['epoch'],lines=located)
def arrow(b):
    with pa.ipc.open_stream(pa.BufferReader(b))as rd:return rd.read_all()
def layouts_and_order(log):
    # Only the HF numerical datasets are used. All text matching stays in memory and uses byte equality.
    ln=old('length','checks/pairs.json');bind=old('pair-shift','inputs/mapping.json');lay=old('pair-shift','inputs/layouts.json')
    data=origin('data/iter1/D1/train.json')
    assert len(ln)==len(data.splitlines())==3965 and all(x['j']==j for j,x in enumerate(ln))
    order=np.random.default_rng(42).permutation(3965)
    all_keys=[('index_shuffle','cache-5bd26238abbc0240.arrow'),('index_filter','cache-37f97fe61d44a585.arrow'),('token','cache-1200e6b64452d4c3.arrow')]
    base={};rankinfo=[];colnames=[p+'_input_ids'for p in ('prompt','chosen','rejected')]
    for rank in range(8):
        d=B/'cache/ranks'/('rank-'+str(rank))/'json/default-497ba8e75922c8c8'
        f,=d.glob('*/*/dataset_info.json')
        meta=json.loads(take(f))
        assert meta['splits']['train']['num_examples']==len(ln) and meta['download_checksums'][str(B/'data/iter1/D1/train.json')]['num_bytes']==len(data)
        report={}
        for tag,name in all_keys:
            b=take(f.parent/name);report[tag]=sha(b)
            T=arrow(b)
            assert T.num_rows==len(ln)
            if not rank:base[tag]=T
            if tag=='token':
                assert T.select(colnames).equals(base[tag].select(colnames))
            else:
                target=order if tag=='index_shuffle' else np.arange(len(ln))
                assert np.array_equal(T['indices'].to_numpy(),target)
        rankinfo.append(report)
    T=base['token']
    # Join on archived D1 line. Compare answers and prompt in memory; no text output.
    inverse=np.argsort(order)
    sample=random.Random(42).sample(range(len(ln)),3)
    assert sorted(set(map(int,re.findall(rb'Prompt sample (\d+) of the raw training set:',log))))==sorted(sample)
    for i in sample:
        for col in ['prompt','chosen','rejected']:
            s=(col.title()+f' sample {i} of the raw training set:\n\n').encode()+T[col][i].as_py().encode()
            assert s in log
    for j,line in enumerate(data.splitlines()):
        obj=json.loads(line);k=int(inverse[j])
        for col in ['chosen','rejected']:
            assert T[col][k].as_py()=='<|assistant|>\n'+obj[col][-1]['content']+'<|end_of_text|>\n'
        assert T['prompt'][k].as_py()=='<|system|>\n'+obj['chosen'][0]['content']+'<|end_of_text|>\n<|user|>\n'+obj['prompt']+'<|end_of_text|>\n'
    for i,t in bind.items():
        j=t['raw_index_zero_based'];idx=int(inverse[j]);x=lay[i]
        assert ln[j]['i']==int(i) and T['prompt_input_ids'][idx].as_py()==x['prefix']
        for c,col in zip(x['candidates'],colnames[1:],strict=True):
            assert c['suffix']==T[col][idx].as_py() and len(c['suffix'])+len(x['prefix'])<=2048
    lengths=np.stack([pac.list_value_length(T[k]).to_numpy()for k in colnames],axis=1).astype('int64')
    assert (lengths[:,0]+np.max(lengths[:,1:],axis=1)).max()<=2048
    assert all(T[colnames[0]][i].as_py()[0]==128000 for i in range(len(ln)))
    z=np.array([[t['ht'],t['rt']]for t in ln])
    diff=lengths[inverse,1:]-z
    return ln,order,lengths,dict(separate_caches=8,original_manifest_has_cache=any(k.startswith('cache/ranks/')for k in ORIG),
          numerical_equality_all_ranks=True,arrow_files=rankinfo,all_D1_prompt_and_answer_strings_match=len(ln),
          training_log_sample_indices=sample,matched_sample_fields=len(sample)*3,full_token_layouts_from_archived_pairs=len(bind),
          max_seq=int((lengths[:,0]+np.max(lengths[:,1:],axis=1)).max()),token_overheads={k:dict(collections.Counter(map(int,diff[:,j])))for j,k in enumerate(('H','R'))})
def sample_order(n):
    ranks=[]
    for rank in range(8):
        ds=range(n)
        sampler=SeedableRandomSampler(ds,replacement=False,num_samples=n,generator=None,data_seed=42)
        sampler.set_epoch(0)
        shard=BatchSamplerShard(BatchSampler(sampler,batch_size=1,drop_last=True),num_processes=8,process_index=rank,split_batches=False,even_batches=True)
        t=np.array(list(shard),dtype=np.int64)
        assert t.shape==(len(shard),1)==(495,1)
        ranks.append(t[:,0])
    stack=np.array(ranks).T
    perm=torch.randperm(n,generator=torch.Generator(device='cpu').manual_seed(42)).tolist()
    assert stack.ravel().tolist()==perm[:3960] and len(set(perm))==n
    assert not torch.cuda.is_initialized()
    return np.array(perm),stack[:492].reshape(123,4,8)
def match(steps,lens,x):
    def norm(v):
        z=rankdata(v).astype(float);z-=z.mean()
        return z/np.linalg.norm(z)
    tests={}
    for j,k in enumerate(['chosen','rejected']):
        y=np.array([-r['logps/'+k] for r in steps])
        t=lens[x,j+1].sum(axis=1)
        assert t.shape==(123,8)
        z=norm(y);arr=np.stack([norm(a) for a in t.T])
        a=arr[0]@z
        halves=[float(norm(t[i,0])@norm(y[i]))for i in (slice(None,61),slice(61,None))]
        controls=[(float(np.roll(row,offset)@z),rank,offset)for rank,row in enumerate(arr)for offset in range(123)if (rank or offset)]
        b,r,off=max(controls)
        tests[k]=dict(main=float(a),controls=len(controls),negative_max=b,negative_rank=r,negative_shift=off,
           halves=halves,pass_test=bool(a>b and min(halves)>0),all_zero_shift=[float(row@z)for row in arr])
    return tests
def run():
    log,steps,tech=audit()
    rows,shuffle,counts,check=layouts_and_order(log)
    perm,x=sample_order(len(rows))
    tests=match(steps,counts,x)
    full=shuffle[perm];assert len(set(full.tolist()))==3965
    result=[]
    for pos,u in enumerate(full):
        k=int(u);y=rows[k];s=int(perm[pos]);valid=pos<3936;iterated=pos<3960
        result.append(dict(position=pos,rank=pos%8 if iterated else None,micro=pos//8+1 if iterated else None,
          step=pos//32+1 if valid else None,case='block' if valid else 'unaccumulated' if iterated else'shard_tail',
          i=y['i'],j=k,processed=s,H_tokens=int(counts[s,1]),R_tokens=int(counts[s,2])))
    ok=all(t['pass_test']for t in tests.values())
    tallies=collections.Counter(z['case']for z in result)
    assert tallies==dict(block=3936,unaccumulated=24,shard_tail=5)
    h=make('schedule',result)
    route='CONSISTENT_RECONSTRUCTION_ONLY' if ok else'NO_ROW_INFERENCE'
    print('scheduled groups',tallies,route);print(tests);print('checks', {k:v for k,v in check.items() if k!='arrow_files'})
    print('seal',make('sealed',dict(decision=PIN,inputs=files,technical=tech,code=scripts('schedule.py'),expected_order_digest=h,checks=check,
         log_correlation=tests,route=route,counts=tallies,rank0_logs_only=True,actual_row_trace=False)))
if __name__=='__main__':run()
