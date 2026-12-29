"""Verify signed inputs and authorise a single phase on one whole-pair transfer only."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
from postcheck import previous
TR=RUN/'training';DATA=TR/'trainer.json';STATE=TR/'formal'
def pin_modules(names):
    return {str(p.relative_to(V3)):hashfile(p)for p in names}
def fresh_digest():
    starts=[read(D2/f'training/start-{i}.json')for i in (0,1)]
    assert starts[0]['initial_kl']==[0.,0.,0.]and starts[1]['initial_kl']is None
    assert all(t['protocol']==DPIN and t['all_inputs_cuda']and t['all_params_cuda']and t['method']=='AdamW-fused' for t in starts)
    assert all(read(D2/f'training/done-{i}.json')['offload'] is False for i in [0,1])
    assert starts[0]['fresh']==starts[1]['fresh']
    return starts[0]['fresh']
def code():
    assert not os.getenv('CUDA_VISIBLE_DEVICES')
    c=verify_cache()
    assert protocol_digest()=='0078556f11f9ec40fdd1aa28d46a168435c4670134aec08c249a338df406b76d'
    assert hashfile(V3PREV/'private/near-kept.json')==hashfile(COLD/'near-kept.json')
    assert len(read(COLD/'near-kept.json'))==26 and c['neighbors']['required_classes']==[]
    assert hashfile(F/'src/panel_math.py')==read(F/'protocol-draft.json')['code']['panel_math.py']
    env=read(V3/'checks/worker-preload.json');gram=read(V3/'checks/proof-grammar.json')
    assert env['ready']and not env['cuda'] and gram['views']==gram['canonical']==gram['equivalent']==576
    assert gram['cases']['allowed_one_suffix']==gram['cases']['alternative_suffix']==576 and gram['rejected']==6864
    gradient=read(V3/'checks/gradient.json')
    for a in [env['modules'],gradient['hashes']]:
        for name,hsh in a.items():assert hashfile((HERE if (HERE/name).is_file()else D2/'src')/name)==hsh
    assert all(gradient['tiny_'+z]['parallel_vs_full_grad_max']<1e-6 for z in ('before','after_synthetic_perturbation'))
    mods='dual_owner relay post_return postcheck return_chain audit_lease engine3 assemble3 update_worker check_gradient3 test_scheduling check_train check_truth3 audit_io audit_sampling audit_admission freeze_fit activate_fit'.split()
    codepins=pin_modules([HERE/(x+'.py')for x in mods]+[V3/'checks'/(f+'.json')for f in ('worker-preload','proof-grammar','gradient','scheduler')])
    return dict(name=c['name'],purpose='one zero-increment calibration, 384 updates, normalized by question source',base_cache=protocol_digest(),
         d2=DPIN,d2_passing=hashfile(D2/'summary.json'),amendment=hashfile(AMEND),prior_supply=hashfile(V3PREV/'SUPPLY_SUMMARY.json'),start_F32=fresh_digest(),modules=codepins,
         named_shares=dict(human=.42,program=.18,solve=.10,extract=.08,verdict=.02,focus=.04,compare=.06,dialogue=.10),schedule=c['schedule'],
         interleave='All 4 human slots in one block. All program twins and their native hard pair, if any, in the same block.',
         numbers='T3 six logits per order. A digit for B context is frozen from the adapter-disabled conditional model for teachers. Never CE any digit.',
         precheck='All cached raw full-vocab logits, coordinates and first-stage exposure. Longest human and program gradient with no step. Three exact zero KLs. Checkpoint roundtrip. Two ranks on CUDA only.',
         leases=c['handoff'],step_lease='2040s deadline including preflight; pause at a completed optimizer step before tail. No optimizer reset on restore.',
         stages=['train','four_panels_and_monitor'],thresholds=hashfile(F/'src/panel_math.py'),panels=c['panels'],test_access_before_last=False)
def authorize(lease_data):
    ensure(lease_data['outcome']=='CACHE_COMPLETE')
    e=read(RUN/'admission.json')
    audit=read(RUN/'audit/admission.json')
    assert audit['reader']==hashfile(HERE/'audit_admission.py')
    assert e['verified']and audit['verified'] and e['trainer']==hashfile(DATA)==audit['trainer']
    assert audit['original_humans']*10>=9*1536 and audit['native_focus']>=1152 and audit['near']==26 and audit['ce_q']>=1 and audit['anchors']==384
    assert audit['records']==96 and audit['program']==576 and audit['ce_verdict']==602
    assert not (RUN/'blocked.json').exists()
    for stage,h in audit['bindings'].items():assert h==hashfile(RUN/'seals'/(stage+'.json'))
    assert len(audit['bindings'])==3
    bundle=dict(trainer=e['trainer'],claims=audit['ce_c'],seals=audit['bindings'],admission=hashfile(RUN/'admission.json'),
          audit=hashfile(RUN/'audit/admission.json'),supply=hashfile(COLD/'supply-mask.json'),donors=hashfile(COLD/'repairs.json'),code=hashfile(V3/'training-plan.json'),
          profiles=pin_modules([RUN/'audit'/(x+'.json')for x in (Q,C,B)]),fresh=fresh_digest(),only_evaluation_after=384,allowed_fits=1)
    file=V3/'fit-admission.json'
    if not file.is_file():assert not list(STATE.glob('start-*.json'))
    write(file,bundle)
    return dict(pin=hashfile(file),trainer=e['trainer'],fresh=bundle['fresh'])
def run_plan(mode):
    legs=previous()
    verify_cache()
    if mode=='finish_cache':
        assert legs[-1]['outcome']=='SEGMENT_LIMIT'and not DATA.exists() and not (RUN/'controls'/(B+'.json')).exists()
        return dict(pin=protocol_digest())
    c=code()
    assert read(V3/'training-plan.json')==c
    assert read(V3/'training-freeze.json')['protocol']==hashfile(V3/'training-plan.json')
    complete=[l for l in legs if l['outcome']=='CACHE_COMPLETE']
    assert len(complete)==1
    base=authorize(complete[0])
    if mode=='train':
        assert LEASE_NO<5
        flag=legs[-1]['outcome']; assert flag in ('CACHE_COMPLETE','SEGMENT_LIMIT')
        if flag=='CACHE_COMPLETE':
            assert not list(STATE.glob('start-*.json')) and not list(STATE.glob('steps/*.json'))
            offset=0
        else:
            last=read(RUN/'segments'/('%02d'%(LEASE_NO-1))/'devices/return.json')
            lst=[read(TR/'runtime'/last['lease']/f'end-{i}.json')for i in (0,1)]
            offset=lst[0]['step'];assert 1<=offset<384
            meta=read(STATE/'snapshots'/str(offset)/'receipt.json')
            assert meta['step']==offset and meta['reason']=='lease'and meta['trainer']==base['trainer']
            assert meta['sha']==hashfile(STATE/'snapshots'/str(offset)/'state.pt')
            for t in lst:assert t['step']==offset and t['adapter']==meta['digest']and t['trainer']==base['trainer']
            for rank in [0,1]:
                assert read(STATE/f'start-{rank}.json')['initial']==base['fresh']
            assert len(list((STATE/'steps').glob('*.json')))==offset*2
            assert all((STATE/'steps'/f'{j:03d}-{i}.json').is_file()for j in range(1,offset+1)for i in [0,1])
        return dict(**base,offset=offset)
    assert mode=='measure'
    assert any(z['outcome']=='TRAINED'for z in legs)and legs[-1]['outcome']in ('TRAINED','SEGMENT_LIMIT')
    from final_access import check_measure
    return check_measure(base)
def freeze():
    assert not list(STATE.glob('start-*.json'))
    v=code()
    write(V3/'training-plan.json',v)
    p=V3/'training-freeze.json'
    sha=hashfile(V3/'training-plan.json')
    if not p.exists():write(p,dict(utc=utc(),protocol=sha,fit_steps=0,panels=0))
    print(sha)
if __name__=='__main__':
    if sys.argv[1:]==['--freeze']:freeze()
    else:print(compact(run_plan(sys.argv[1])))
