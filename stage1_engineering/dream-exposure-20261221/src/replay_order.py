"""Second CPU sampler path on integer arrays. Validate TB scalars and enumerate all local boolean assignments."""
from pathlib import Path
import os,sys,json,hashlib,struct,math,collections,unicodedata,itertools
os.environ['ACCELERATE_USE_CPU']='true'
import numpy as np
from scipy.stats import spearmanr,rankdata
import pyarrow as pa
import torch
from torch.utils.data import DataLoader
from accelerate.data_loader import prepare_data_loader
from tensorboard.compat.proto.event_pb2 import Event
assert sys.flags.isolated and __debug__ and os.environ['CUDA_VISIBLE_DEVICES']==''
R=Path(__file__).resolve().parents[1];B=R.parent/'judge-stage1-20261119/rebuild/run';C=R/'checks'
h=lambda b:hashlib.sha256(b).hexdigest()
j=lambda f:json.loads(f.read_bytes())
local=lambda f:j(C/(f+'.json'))
def validate():
    pins={}
    for k in ['sealed','prestep']:
        d=local(k)
        for p,v in d.get('scripts',d.get('code')).items():assert h((R/'src'/p).read_bytes())==v
        for p,v in d.get('inputs',d.get('pins')).items():
            if p not in pins:assert h((R.parents[1]/p).read_bytes())==v
            assert pins.setdefault(p,v)==v
    return len(pins)
def log():
    f,=B.glob('logs/tensorboard/Mf1-*/events.out.*');pin=j(B.parent/'run-files-sha256.json')[str(f.relative_to(B))]
    assert h(f.read_bytes())==pin=='6b5279f1c2baed803247288a1126888acee8f7bf80e12c8aa5cf23a4d0733ed7'
    data=collections.defaultdict(dict)
    with f.open('rb')as handle:
        while s:=handle.read(8):
            n=struct.unpack('<Q',s)[0];handle.read(4)
            evt=Event.FromString(handle.read(n));handle.read(4)
            for v in evt.summary.value:
                if v.HasField('simple_value') and not v.tag.startswith('train/train_')and v.tag!='train/epoch' and v.tag!='train/total_flos':
                    k=v.tag.removeprefix('train/')
                    assert k not in data[evt.step];data[evt.step][k]=v.simple_value
    check=j(B/'models/Mf1/trainer_state.json')['log_history']
    assert sorted(data)==list(range(1,124))
    for t,v in data.items():
        assert len(v)==11 and all(np.float32(check[t-1][k])==x for k,x in v.items())
    return data,dict(path=str(f.relative_to(R.parents[1])),sha256=pin,scalars=123*11)
def order():
    hdr=local('sealed');rows=local('schedule')
    assert len(rows)==3965 and len(set(t['j']for t in rows))==3965
    assert len(set(t['i']for t in rows))==3965
    pairs=j(R.parent/'dream-length-20261216/checks/pairs.json')
    assert all(pairs[v['j']]['i']==v['i'] and pairs[v['j']]['ht']+8==v['H_tokens']and pairs[v['j']]['rt']+8==v['R_tokens']for v in rows)
    positions=[]
    for rank in range(8):
        src=B/'cache/ranks'/('rank-'+str(rank))/'json/default-497ba8e75922c8c8'
        f,=src.rglob('cache-5bd26238abbc0240.arrow')
        ix=pa.ipc.open_stream(f.read_bytes()).read_all()['indices'].to_pylist()
        # Use the original library's prepare_data_loader, feeding only row numbers.
        torch.random.default_generator.manual_seed(42)
        dl=DataLoader(ix,shuffle=True,batch_size=1,drop_last=True,num_workers=0)
        shard=prepare_data_loader(dl,device=torch.device('cpu'),num_processes=8,process_index=rank,split_batches=False,
                                  put_on_device=False,even_batches=True,use_seedable_sampler=True,data_seed=42,dispatch_batches=False)
        shard.set_epoch(0)
        a=[int(m.item())for m in shard]
        assert len(a)==len(shard)==495 and a==[r['j'] for r in rows if r['rank']==rank]
        positions.append(a)
    assert not torch.cuda.is_initialized()
    for t,x in enumerate(zip(*positions)):
        for r,ix in enumerate(x):
            v=rows[8*t+r]
            assert v['micro']==t+1 and v['j']==ix and v['rank']==r
            assert v['step']==(t//4+1 if t<492 else None)
    assert set(range(len(rows)))-set(sum(positions,[]))=={r['j'] for r in rows if r['case']=='shard_tail'}
    return rows,pairs
def matches(rows,data):
    perf={}
    for tag,role in [('H_tokens','chosen'),('R_tokens','rejected')]:
        tx=np.array([r[tag]for r in rows[:3936]],float).reshape(123,4,8).mean(axis=1)
        ty=np.array([-data[k]['logps/'+role] for k in range(1,124)])
        observed=local('sealed')['log_correlation'][role]
        assert math.isclose(spearmanr(tx[:,0],ty).statistic,observed['main'])
        top=sorted([(float(np.corrcoef(rankdata(tx[:,idx]),np.roll(rankdata(ty),-off))[0,1]),idx,off)
                  for off in range(123)for idx in range(8)],reverse=True)
        assert top[0][1:]==(0,0) and math.isclose(top[1][0],observed['negative_max'])
        perf[role]=top[:2]
    return perf
def first_index(rows):
    data=(B/'data/iter1/D1/train.json').read_bytes().splitlines()
    f,=(B/'cache/ranks/rank-1/json/default-497ba8e75922c8c8').rglob('cache-1200e6b64452d4c3.arrow')
    T=pa.ipc.open_stream(f.read_bytes()).read_all()
    first=collections.defaultdict(dict);seen={}
    for row in rows[:3936]:
        x=json.loads(data[row['j']]);k=row['step']
        text=x['prompt'];a=x['chosen'][-1]['content'];b=x['rejected'][-1]['content']
        p,u,v=(tuple(T[w+'_input_ids'][row['processed']].as_py())for w in ['prompt','chosen','rejected'])
        canon=' '.join(unicodedata.normalize('NFKC',text).lower().casefold().split())
        feats={'canonical':[canon],'prompt':[text],'context':[p],'text_both':[(a,b)],'text_any':[a,b],'role_H':[(p,u)],'role_R':[(p,v)],
            'both':[(p,u,v)],'context_answer':[(p,v),(p,u)]}
        vals={tag:all(first[tag].setdefault(s,k)==k for s in set(values))for tag,values in feats.items()}
        # Ensure both keys are inserted even when a repeated value caused all() to short circuit.
        for tag,keys in feats.items():
            for h in keys:first[tag].setdefault(h,k)
        vals['strict_all']=all(vals.values());seen[row['i']]=vals
    return seen
def checksteps(rows,meta,data):
    marks={r['i']:r for r in j(R.parent/'dream-direction-20261221/checks/joined.json')}
    seen=first_index(rows)
    info=local('prestep');s=local('prestep-rows')
    options={i:[v for v in itertools.product((0,1),repeat=4) if sum(v)==i]for i in range(5)}
    groups=collections.defaultdict(list);worst=collections.defaultdict(list)
    locked=set()
    for t,rec in enumerate(s,1):
        d=data[t];k=int(4*d['rewards/accuracies'])
        assert rec['step']==t and rec['k']==k and rec['r']==d['rewards/rejected']and rec['h']==d['rewards/chosen']
        assert rec['margin']==d['rewards/margins']
        zero=round(d['loss'],4)
        assert rec['loss']==zero
        caps=[]
        for threshold,f in ((.64,'L64'),(.60,'L60')):
            n=sum(i*threshold>32*(zero+.00005)+1e-10 for i in range(1,33))
            assert n==rec[f];caps.append(n)
        active=rows[32*(t-1):32*t]
        pieces=collections.defaultdict(list)
        for r in active:
            i=r['i'];p=meta[r['j']];m=marks.get(i,{})
            flags={**seen[i],'reviewed':i in marks,'reversal':m.get('label')=='-','support':m.get('label')=='+',
               'M0':p['s']=='M0','Mi':p['s']=='Mi','strict':bool(m.get('strict')),'double':bool(m.get('repeated'))}
            for name,state in flags.items():pieces[name].append(state)
            if m.get('label')=='-' and r['rank']==0 and k==4:
                assert flags['strict_all'];locked.add(i)
        for name,z in pieces.items():
            v=z[::8]
            assert rec['local'][name]==sum(v) and rec['all_ranks'][name]==sum(z)
            poss=[sum(bit for bit,included in zip(y,v)if included)for y in options[k]]
            groups[name].append((sum(v),min(poss),max(poss)))
            worst[name].append([sum(z),*[max(0,n-z.count(False))for n in caps]])
    for name,out in groups.items():
        q=info['local_bounds'][name]
        assert [q[k]for k in ['n','low','high']]==list(map(sum,zip(*out)))
        q=info['global_loss_assumption_bounds'][name]
        assert [q[k]for k in ['n','bound_64','bound_60']]==list(map(sum,zip(*worst[name])))
    assert sum(int(4*q['rewards/accuracies'])for q in data.values())==info['summary']['k']==404
    assert len(locked)==5
    return dict(subsets=len(groups),strict_first_seen_reversals_certain=len(locked),rank0_matches=404,feasible_local_patterns=16,global_loss_floors=2)
def main():
    n=validate();data,tb=log();rows,meta=order()
    result=dict(passed=True,tensorboard=tb,validated_artifacts=n,cpu_devices=1,model_loads=0,emulated_processes=8,checked_positions=3960,
        confirmed_steps=123,reconstructed_optimizer_positions=3936,correlations=matches(rows,data),steps=checksteps(rows,meta,data),
        source=h(Path(__file__).read_bytes()))
    f=C/'independent-order.json'
    if not f.exists():f.write_text(json.dumps(result,allow_nan=False,indent=1,sort_keys=True)+'\n')
    assert j(f)=={**result,'correlations':{k:[list(r)for r in v]for k,v in result['correlations'].items()}}
    print(result)
if __name__=='__main__':main()
