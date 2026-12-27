"""Check both historical step orders, recover membership by exact source row and digest; CPU only."""
import sys,collections,re,random,importlib,math
from pathlib import Path
import pyarrow as pa,pyarrow.compute as pc
import numpy as np, torch
from scipy.stats import rankdata
from torch.utils.data import BatchSampler
from accelerate.data_loader import SeedableRandomSampler,BatchSamplerShard
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
take(A/'SHARED.md','1993745a72ddbc20b3b55c28da543a886ed422f98922bb4cdab1033770adf9af')
take(ROOT/'src/run_chain.py','8ff9eff13c2346292b1428aa7d95d8ac0513f7d5ccc7022de5e8b2b89b484abb')
S=ROOT/'src/frozen/src'
for k,z in [('score_validation','914eaa458b88a09b22b3f074a5eb55b5fc37c04eb6bcfc06643e5ddd2f44fdb9'),('length_pairing','9af69ded1f0a230f620250e4276acfa9370ac8ea9d04e2c4048e084202d2e3d8'),('build_pairs','2fcf35d511bf816c13c2049060652cf53a2940f30482b873a6c546a9cbd99b1e')]:
    take(S/(k+'.py'),z)
sys.path.insert(0,str(S))
from score_validation import remove_invalid_candidates
from length_pairing import select_first_distinct_pair
def digest(s):return sha(s.encode())
def data():
    c,f=[json.loads(origin('data/iter0/0_'+k+'_judgement.json'))for k in ['chosen','future']]
    assert len(c)==len(f)==5000
    line={k:[]for k in ['Mf0','M1']};saved={};counts=collections.Counter()
    for i,(x,y)in enumerate(zip(c,f,strict=True)):
        assert x['prompt']==y['prompt'];q=digest(x['prompt'])
        a,b=map(remove_invalid_candidates,(x,y))
        for arm,fut in [('Mf0',None),('M1',b)]:
            sel=select_first_distinct_pair(a,a,fut,max_chosen_characters=2500)
            if not sel['valid']:continue
            h,l=sel['chosen'],sel['rejected'];assert l['source']=='Mi'
            row=dict(i=i,j=len(line[arm]),q=q,H=digest(h['text']),R=digest(l['text']),source=h['source'],score=h['score'],low=l['score'],
                     letters=[len(h['text']),len(l['text'])])
            line[arm].append(row);counts[arm,h['source']]+=1
    assert counts=={('Mf0','Mi'):4222,('M1','Mi'):347,('M1','Mf'):4281}
    return line
def cache(rows,arm,folder,tags):
    n=len(rows);raw=origin(f'data/iter0/{folder}/train.json');orig=raw.splitlines();assert n==len(orig)
    order=np.random.default_rng(42).permutation(n)
    inverse=np.argsort(order)
    log=origin('logs/'+arm+'.log');sample=random.Random(42).sample(range(n),3)
    assert sorted(set(map(int,re.findall(rb'Prompt sample (\d+) of the raw training set:',log))))==sorted(sample)
    for needle in ('Decontaminated 0 (0.00%)',f'Total optimization steps = {n//32}',f'Num examples = {n:,}','group_by_length=False','data_seed=42,','dataloader_drop_last=True,',"'split_batches': False","'use_seedable_sampler': True",'Total train batch size (w. parallel, distributed & accumulation) = 32'):
        assert needle.encode() in log,needle
    nums=[k+'_input_ids'for k in ('prompt','chosen','rejected')];base=None;witness=[]
    for tag in tags:
        for r in range(8):
            d,=(B/f'cache/ranks/rank-{r}/json').glob(f'default-{tag}/*/*/dataset_info.json')
            m=json.loads(take(d));assert m['splits']['train']['num_examples']==n and m['download_checksums'][str(B/f'data/iter0/{folder}/train.json')]['num_bytes']==len(raw)
            found=set()
            for p in sorted(d.parent.glob('cache-*.arrow')):
                if '_of_'in p.name:continue
                with pa.ipc.open_stream(str(p))as stream:
                    names=stream.schema.names
                if 'indices'not in names and not set(nums)<=set(names):continue
                buf=take(p)
                with pa.ipc.open_stream(pa.BufferReader(buf))as stream:t=stream.read_all()
                assert t.num_rows==n
                if 'indices'in names:
                    y=t['indices'].to_numpy()
                    item='shuffle' if np.array_equal(y,order)else'identity'
                    if item=='identity':assert np.array_equal(y,np.arange(n))
                else:
                    item='tokens'
                    if base is None:base=t
                    assert base.select(nums).equals(t.select(nums))
                assert item not in found;found.add(item)
            assert found=={'tokens','identity','shuffle'}
            witness.append(tag+'-'+str(r))
    for j,(r,v)in enumerate(zip(rows,orig,strict=True)):
        record=json.loads(v);t=int(inverse[j]);msg=record['prompt']
        assert r['j']==j and digest(msg)==r['q']
        for col,k in [('chosen','H'),('rejected','R')]:
            s=record[col][-1]['content']
            assert base[col][t].as_py()=='<|assistant|>\n'+s+'<|end_of_text|>\n' and digest(s)==r[k]
        assert base['prompt'][t].as_py()=='<|system|>\n'+record['chosen'][0]['content']+'<|end_of_text|>\n<|user|>\n'+msg+'<|end_of_text|>\n'
    for x in sample:
        for k in ['prompt','chosen','rejected']:assert (k.title()+f' sample {x} of the raw training set:\n\n'+base[k][x].as_py()).encode()in log
    ids=np.stack([pc.list_value_length(base[a]).to_numpy()for a in nums],axis=-1).astype('i8')
    assert max(ids[:,0]+ids[:,1:].max(1))<=2048
    return order,ids,dict(cache_sets=witness,verified=n,check_sample=sample,max_seq=int(max(ids[:,0]+ids[:,1:].max(1))))
def calc(arm,rows,folder,tags):
    order,lens,hist=cache(rows,arm,folder,tags)
    n=len(order);sz=n//32
    h=json.loads(origin('models/'+arm+'/.done.json'))['files']
    state=json.loads(take(B/'models'/arm/'trainer_state.json',h['trainer_state.json']))
    logs=state['log_history'][:sz]
    assert all(z['step']==i and abs(z['epoch']-4*i/(n//8))<1e-12 for i,z in enumerate(logs,1))
    paths=[]
    for rank in range(8):
        s=SeedableRandomSampler(range(n),replacement=False,data_seed=42,generator=None,num_samples=n)
        s.set_epoch(0);v=BatchSamplerShard(BatchSampler(s,1,True),8,rank,split_batches=False)
        paths.append([i for i, in v])
    arr=torch.randperm(n,generator=torch.Generator(device='cpu').manual_seed(42)).numpy()
    assert np.array_equal(np.asarray(paths).T.ravel(),arr[:n//8*8])and not torch.cuda.is_initialized()
    ix=arr[:sz*32].reshape(sz,4,8);seq=[]
    seen=set()
    for pos,k in enumerate(arr):
        j=int(order[k]);x=rows[j];assert x['j']==j
        if pos%32==0:seen.update(v['q']for v in seq[-32:])
        used=pos<sz*32
        seq.append(dict(**x,position=pos,processed=int(k),step=(pos//32+1 if used else None),rank=(pos%8 if used else None),
             lengths=lens[k].tolist(),fresh=x['q']not in seen))
    def cn(v):
        a=rankdata(v);a-=a.mean();return a/np.linalg.norm(a)
    alignment={}
    for j,k in enumerate(['chosen','rejected']):
        x=lens[ix,j+1].sum(1);y=np.asarray([-u['logps/'+k]for u in logs])
        f=lambda a,z:float(cn(a)@cn(z))
        neg=[(f(np.roll(x[:,m],off),y),m,off)for off in range(sz)for m in range(8)if off or m]
        top=max(neg)
        rho=f(x[:,0],y);h0=sz//2
        half=[f(x[r,0],y[r])for r in [slice(h0),slice(h0,None)]]
        assert min(half)>0 and rho>top[0]
        alignment[k]=dict(rho=rho,half=half,best_other=top,other_count=len(neg))
    print(arm,'order checked',alignment)
    return seq,dict(alignment=alignment,cache=hist)
def main():
    line=data();evidence={};z={}
    for arm,d,ids in [('Mf0','D1',['4db87b34108638ce','784401181c7b6497']),('M1','D2',['1be7221bf7e74020'])]:
        z[arm],evidence[arm]=calc(arm,line[arm],d,ids)
    out=make('prior-order',z)
    make('prior-order-evidence',dict(arms=evidence,rows=out,pins=files,code=scripts('shared_order.py')))
main()
