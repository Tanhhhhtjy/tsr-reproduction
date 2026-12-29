"""Read-only replay. No subprocesses, network, lease dispatch, inference, or filesystem changes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import freeze_fit,final_access,audit_io,check_train,independent_panels
import panel_episode as ep,panel_archive as ar, paired_monitor as mon
def verify(full=False):
    prereq()
    for k,x in read(V3/'frozen-inputs.json')['readouts'].items():assert hashfile(V3/(k+'.json'))==x
    assert freeze_fit.code()==read(V3/'training-plan.json')
    assert final_access.binding()==read(V3/'measure-plan.json')
    assert hashfile(COLD/'near-kept.json')==hashfile(V3PREV/'private/near-kept.json')
    assert hashfile(V3PREV/'run/seals/neighbors.json')==read(V3/'checks/amendment.json')['prior_raw_seal']
    steps=0;stage_checks={};ui=None
    for st in (Q,C,B,T,V,U):
        audit=RUN/'audit'/(st+'.json')
        if not audit.exists():continue
        z=read(audit)
        assert z['seal']==hashfile(RUN/'seals'/(st+'.json'))
        index=read(RUN/'seals'/(st+'.json'))
        assert z['all_rows'] and z.get('manifest',index['manifest'])==index['manifest']
        home=RUN/'inputs'/st
        manifest=check_frozen(home/'manifest.json',index['manifest'])
        assert len(index['rows'])==manifest['count']==z['requests']
        assert z['per_direction']==hashfile(RUN/'audit'/(st+'-directions.json'))
        for name,h in index['batches'].items():
            p=RUN/'raw'/st/name
            w=check_frozen(p/'receipt.json',h)
            assert w['input']==manifest['batches'][name]['sha']==hashfile(home/(name+'.json'))
            for k,row in w['rows'].items():assert index['rows'][k]==dict(group=name,row=row)
        if full:
            if ui is None:ui=audit_io.jobs.interface()
            rows,stat=audit_io.replay(st,lambda k,x,y,m:audit_io.incremental(ui,st,k,x,y,m))
            assert rows==read(RUN/'audit'/(st+'-directions.json'))and all(stat[k]==z[k]for k in stat)
        stage_checks[st]=z['requests']
    if (RUN/'independent-training.json').exists():
        state=RUN/'training/formal'
        z=check_train.post(RUN/'training')
        assert z==read(RUN/'independent-training.json')
        steps=z['optimizer_steps'];assert steps==384
        assert hashfile(state/'last/adapter_model.safetensors')==read(RUN/'endpoint-proof.json')['raw_weights_sha']
        assert hashfile(state/'snapshots/384/state.pt')==read(state/'snapshots/384/receipt.json')['sha']
    ev=RUN/'evaluation'
    if (ev/'decision.json').exists():
        assert steps==384
        assert sorted(stage_checks)==sorted([Q,C,B,T,V,U])
        decision=read(ev/'decision.json')
        for n,dig in decision['digests'].items():assert hashfile(ev/n)==dig
        e=read(ev/'work.json')['pairs'];assert len(e)==1276
        idx=ep.direction_index({r['qid']for r in e.values()},e)
        rec=read(ev/'panel-readings.json');seal=read(ev/'seals/outputs.json')
        frozen=read(ev/'authorized-join.json');assert frozen['seal']==idh(seal)
        bound=frozen['archive'];data=ar.rebuild(bound,e)
        report=ep.reduction(idx,rec,seal,lambda:data)
        ck=independent_panels.check(idx,rec,data,bound,e,report,report['health'])
        assert report['verdict']==read(ev/'panels.json')and ck==decision['independent']
        m=read(ev/'monitor-readings.json')
        chosen=read(HROOT/'monitor.json');h=read(HROOT/'people.json');p=read(HROOT/'program.json')
        watch=mon.monitor(chosen,h,p,m['before'],m['after'],'endpoint')
        assert idh(watch)==idh(read(ev/'monitor.json'))
        assert independent_panels.recheck_monitor(chosen,h,p,m['before'],m['after'],watch)==decision['monitor']
        assert ep.final_report(True,report,watch,decision['diagnostics'])==decision['route']
    verdict='in progress'
    if (V3/'FIT_SUMMARY.json').exists():
        s=read(V3/'FIT_SUMMARY.json')
        assert s['steps']==steps
        assert s['resources']==read(RUN/'resources.json')
        for leg in s['resources']['segments']:
            assert leg['sha']==hashfile(F.parent/leg['receipt'])
        if steps==384:assert decision['route']==s['route'] and s['panels_measured']==4
        verdict=s['route']
    return dict(verified=True,stages=stage_checks,steps=steps,read_logit_bytes=bool(full),result=verdict)
if __name__=='__main__':print(compact(verify('--full-logits'in sys.argv)))
