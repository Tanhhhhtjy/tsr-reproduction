"""Prior branches of the same reconstruction, matched reward convention. No model calls."""
import sys,math,collections,struct,ast,re,io
from pathlib import Path
import yaml,numpy as np
from tensorboard.compat.proto.event_pb2 import Event
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
take(A/'ROUND_ZERO.md','ea47738948b50913fd63f885e05ce3e98ed93051d873e13fffeaff2ac226990a')
expected={'Mf0':('M0','iter0/D1',4222,131),'M1':('M0','iter0/D2',4628,144),'Mf1':('M1','iter1/D1',3965,123)}
def verify_branch(label):
    root,path,n,t=expected[label]
    cfg=yaml.safe_load(origin('configs/'+label+'.yaml'))
    assert cfg.pop('model_name_or_path')==str(B/'models'/root) and cfg.pop('dataset_mixer')=={str(B/'data'/path):1.0}
    assert cfg.pop('hub_model_id')==label and cfg.pop('output_dir')==str(B/'models'/label)
    assert cfg['per_device_train_batch_size']==1 and cfg['gradient_accumulation_steps']==4 and cfg['dataloader_drop_last']
    assert float(cfg['learning_rate'])==5e-7 and cfg['num_train_epochs']==1 and cfg['beta']==0.1 and cfg['logging_steps']==1
    done=json.loads(origin('models/'+label+'/.done.json'));log=json.loads(origin('logs/'+label+'.json'))
    assert log['run_id']==done['run_id'] and log['exit']==0 and done['global_step']==t==n//32
    assert len(set(log['visible'].split(',')))==8
    stats=json.loads(origin('data/'+path+'/stats.json'))
    assert stats['n_pairs']==n and stats['n_prompts']==5000 and stats['retained_tie_pairs']==0
    fields={k:stats[k] for k in ['chosen_length_mean','rejected_length_mean','absolute_length_gap_mean','signed_length_gap_mean','n_prompts','n_pairs']}
    fields['chosen_current']=stats['retained_chosen_from_Mi'];fields['chosen_future']=stats.get('retained_chosen_from_Mf',0)
    fields['rejected_current']=stats['rejected_from_Mi'];fields['rejected_previous']=stats.get('rejected_from_M0',0)
    assert fields['chosen_current']+fields['chosen_future']==fields['rejected_current']+fields['rejected_previous']==n
    saved=[]
    for f in [f'checkpoint-{t}/trainer_state.json','trainer_state.json']:
        v=json.loads(take(B/'models'/label/f,done['files'][f]))
        assert v['global_step']==t and v['is_world_process_zero'] and v['is_local_process_zero']
        saved.append([x for x in v['log_history']if 'loss'in x])
    assert saved[0]==saved[1] and len(saved[0])==t
    traces=origin('logs/'+label+'.log')
    for w in ['loss_type=sigmoid,','label_smoothing=0.0,','logging_steps=1,','logging_nan_inf_filter=False,','sync_ref_model=False,','use_weighting=False,','disable_dropout=True,','reference_free=False,','beta=0.1,','rpo_alpha=None,','f_divergence_type=FDivergenceType.REVERSE_KL,']:
        assert w.encode()in traces
    xlog=[ast.literal_eval(s.decode())for s in re.findall(rb"\{'loss': [^{}]+?'epoch': [^{}]+?\}",traces)]
    assert len(xlog)==t
    pattern=f'logs/tensorboard/{label}-'
    tb={};complete=[]
    for name in sorted(k for k in ORIG if k.startswith(pattern) and '/events.out.'in k):
        stream=io.BytesIO(origin(name));ev=collections.defaultdict(dict)
        while h:=stream.read(8):
            size=struct.unpack('<Q',h)[0];stream.read(4)
            y=Event.FromString(stream.read(size));stream.read(4)
            for e in y.summary.value:
                if e.HasField('simple_value')and e.tag.startswith('train/') and e.tag[6:]in xlog[0] and e.tag!='train/epoch':
                    assert e.tag[6:]not in ev[y.step]
                    ev[y.step][e.tag[6:]]=e.simple_value
        tb[name]=len(ev)
        if len(ev)==t:complete.append(ev)
    assert len(complete)==1
    ev=complete[0];snap=[]
    for i,(r,q)in enumerate(zip(saved[0],xlog,strict=True),1):
        assert i==r['step'] and all((round(r[key],2)if key=='epoch'else r[key])==z for key,z in q.items())
        assert len(ev[i])==11 and all(np.float32(r[key])==v for key,v in ev[i].items())
        rr=lambda k:r['rewards/'+k];a=rr('accuracies')
        assert a in (0,0.25,0.5,0.75,1)
        snap.append(dict(step=i,k=int(4*a),h=rr('chosen'),r=rr('rejected'),margin=rr('margins'),loss=r['loss']))
    assert all(snap[0][k]==0 for k in ('k','h','r','margin'))and snap[0]['loss']==.6914
    if label=='Mf1':
        assert all(all(row[k]==v for k,v in d.items())for row,d in zip(load('prestep-rows'),snap,strict=True))
    attempts=[json.loads(origin(k))for k in sorted(ORIG)if k.startswith('logs/attempts/'+label+'-')and k.endswith('.json')]
    assert sum(r['exit']==0 for r in attempts)==1
    return cfg,snap,dict(origin=root,data=path,run=done['run_id'],sources=fields,global_positions=t*32,attempt_exit=[k['exit']for k in attempts],tb_steps=tb,scalars=11*t)
def summary(s):
    n=len(s);avg=lambda k:math.fsum(v[k]for v in s)/n
    k=sum(x['k']for x in s)
    return dict(step=[s[0]['step'],s[-1]['step']],steps=n,positive=k,local=4*n,share=k/(4*n),all_four=sum(x['k']==4 for x in s),
        both_down=sum(max(x['r'],x['h'])<0 for x in s),both_down_r_more=sum(x['r']<x['h']<0 for x in s),R_below_H=sum(x['r']<x['h']for x in s),
        H_gain=sum(x['h']>0 for x in s),R_down=sum(x['r']<0 for x in s),local_counts=collections.Counter(x['k'] for x in s),
        means={k:avg(k) for k in ('h','r','margin','loss')})
def main():
    data={};res={};same=None
    for arm in expected:
        c,s,r=verify_branch(arm)
        if same is None:same=c
        assert c==same
        n=len(s);t=[i*n//3 for i in range(4)]
        d=summary(s);res[arm]=dict(**r,all=d,without_first=summary(s[1:]),thirds=[summary(s[a:b])for a,b in zip(t,t[1:])])
        data[arm]=s
        print(arm,d, 'thirds',[(q['positive'],q['local'])for q in res[arm]['thirds']], 'tb',list(r['tb_steps'].values()))
    assert res['Mf0']['sources']['rejected_previous']==res['M1']['sources']['rejected_previous']==0
    assert res['Mf0']['sources']['chosen_future']==0 and res['M1']['sources']['chosen_future']==4281
    code=scripts('round_zero.py')
    make('earlier',dict(arms=res,raw_rows=make('earlier-rows',data),configuration=same,pins=files,code=code,independent_experiments=False))
main()
