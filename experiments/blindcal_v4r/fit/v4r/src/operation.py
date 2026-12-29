"""Explicit CPU barriers. The lease owner never consumes labels. Authorize evaluation from step 384 only."""
import sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
def directory_test(path):
    path.mkdir(parents=True,exist_ok=True)
    assert path.is_dir() and path.resolve()==path and path.is_relative_to(V4)
    with tempfile.TemporaryDirectory(dir=path)as d:
        test=Path(d)/'cpu.json'
        write(test,{'seal':'ok'})
        assert read(test)=={'seal':'ok'}
def dirs():
    folders=['audit','seals','controls','evaluation/seals','evaluation','training/runtime','training/formal/steps','training/formal/snapshots']
    folders+=[k+'/'+st for st in STAGES for k in ['inputs','raw']]
    for k in folders:directory_test(RUN/k)
    return folders
def chain():
    files=sorted((RUN/'segments').glob('*/lease-final.json'))
    for i,f in enumerate(files,2):
        a=read(f)
        assert a['full_handoff_check']and a['segment']==i and a['protocol']==hashfile(V4/'protocol.json')
        assert a['seconds']<=2100 and a['outcome'] not in ('INCOMPLETE','STOP_Q','STOP_HUMAN')
    return files
def phase(stage):
    save(RUN/'cursor.json',dict(stage=stage,at=utc(),protocol=hashfile(V4/'protocol.json')))
def ready(mode,number):
    prereq();l=chain();assert number==len(l)+2 and 2<=number<=6
    cursor=RUN/'cursor.json'
    assert not (RUN/'blocked.json').exists()
    if not cursor.exists():
        assert mode=='cache' and not l
        phase(Q)
    assert read(cursor)['protocol']==hashfile(V4/'protocol.json')
    state=read(cursor)['stage']
    if mode=='cache':assert state in (Q,C,B)or state.startswith('reserve-')
    if mode=='measure':
        assert state in (T,V,U)
        import measure_barrier
        measure_barrier.config()
    if mode=='train':
        assert state=='train'
        assert not (RUN/'training/formal/done-0.json').exists()
        assert read(V4/'fit-admission.json')['trainer']==hashfile(RUN/'training/trainer.json')
        return state
    assert read(RUN/'inputs'/state/'manifest.json')['binding']==DPIN
    directory_test(RUN/'raw'/state)
    return state
def training_permit(root,number,tag,begin,proto):
    tr=RUN/'training';s=tr/'formal';x=read(V4/'fit-admission.json')
    assert x['trainer']==hashfile(tr/'trainer.json') and x['protocol']==proto and x['verified']
    steps=sorted((s/'steps').glob('*.json'));assert len(steps)%2==0
    offset=len(steps)//2
    if offset:
        assert read(chain()[-1])['outcome']=='TRAIN_PAUSED'
        assert set(steps)=={s/'steps'/f'{i:03d}-{r}.json'for i in range(1,offset+1)for r in (0,1)}
        snap=s/'snapshots'/str(offset)
        assert read(snap/'receipt.json')['sha']==hashfile(snap/'state.pt')
        assert read(snap/'receipt.json')['reason']=='lease'
    else:assert not any(read(f)['mode']=='train'for f in chain())
    assert 0<=offset<384
    (tr/'runtime'/tag).mkdir(exist_ok=False)
    permit=dict(accepted=True,fit=True,study='BlindCheck-Cal-v4r',initial_fit=True,steps=384,
        trainer=x['trainer'],d4=DPIN,backend='adamw_fused',deadline=begin+2055,start=begin,uuid=UIDS,segment=number,lease=tag,
        protocol=proto,offset=offset,fresh='2d753817472ac39427e8e861a200c7409e3edb0e64567b90957fa3585888504b')
    write(root/'signals/permit.json',permit)
def call(root,stage,mode,deadline,proto):
    assert proto==hashfile(V4/'protocol.json') and read(RUN/'cursor.json')['stage']==stage
    assert (mode=='measure')==(stage in (T,V,U))
    a=read(RUN/'evaluation/access.json')if mode=='measure'else {}
    p=RUN/'inputs'/stage/'manifest.json'
    directory_test(RUN/'raw'/stage)
    write(root/'signals'/(stage+'.json'),dict(protocol=proto,manifest=hashfile(p),
            adapter=a.get('digest'),adapter_receipt=a.get('weights'),deadline=deadline))
    save(root/'signals/current.json',dict(stage=stage))
def advance(mode,stage):
    prereq()
    assert read(RUN/'cursor.json')['stage']==stage
    if mode=='cache':
        import cache3
        nxt=cache3.advance(stage)
    else:
        import measure_barrier
        assert mode=='measure'
        measure_barrier.process(stage)
        nxt={T:V,V:U,U:'MEASURE_FINISHED'}[stage]
    raw=RUN/'seals'/(stage+'.json')
    write(RUN/'controls'/(stage+'.json'),dict(stage=stage,seal=hashfile(raw),next=nxt))
    phase(nxt);print('CPU barrier',stage,'->',nxt)
def admit():
    prereq();f=chain()[-1]
    assert read(f)['outcome']=='CACHE_FINISHED' and read(RUN/'cursor.json')['stage']=='CACHE_FINISHED'
    import audit_io,assemble3
    rec={}
    for path in sorted((RUN/'seals').glob('*.json')):
        stage=path.stem
        assert stage in (Q,C,B)or stage.startswith('reserve-')
        rec[stage]=audit_io.replay_stage(stage)
    assert set(rec)>={Q,C,B}
    try:assemble3.run()
    except assemble3.SupplyError as e:
        write(RUN/'blocked.json',dict(code=str(e),utc=utc(),n_steps=0));raise
    token=read(RUN/'admission.json');assert token['verified']
    write(V4/'fit-admission.json',{**token,'protocol':hashfile(V4/'protocol.json'),'receipts':idh(rec),'cache_return':hashfile(f)})
    phase('train')
def endpoint():
    prereq();f=chain()[-1]
    assert read(f)['outcome']=='TRAINED' and read(RUN/'cursor.json')['stage']=='train'
    import check_train,panel_episode as epi,measure_barrier
    tr=RUN/'training';s=tr/'formal'
    audit=check_train.post(tr)
    write(RUN/'independent-training.json',audit)
    permission=dict(evaluation_only=True,source_arms=['final-384'],fit_done=True,lease_return=True,phase='panel-live',
        training_segment=f.parent.name,protocol=hashfile(V4/'fit-admission.json'),independent=hashfile(RUN/'independent-training.json'),
        weights=hashfile(s/'last/receipt.json'),adapter=hashfile(s/'last/adapter_model.safetensors'),
        snapshot=hashfile(s/'snapshots/384/receipt.json'),digest=audit['last'],steps=[hashfile(s/f'steps/384-{i}.json')for i in (0,1)],
        frozen_arms=epi.UPSTREAM,safety=epi.ADMIT,diverse=epi.DIVERSE)
    epi.demand_last(permission,RUN)
    write(RUN/'evaluation/access.json',permission)
    measure_barrier.prepare()
    phase(T)
if __name__=='__main__':
    hidden_cpu()
    {'advance':advance,'admit':admit,'endpoint':endpoint,'dirs':dirs}[sys.argv[1]](*sys.argv[2:])
