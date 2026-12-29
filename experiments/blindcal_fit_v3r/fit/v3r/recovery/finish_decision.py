"""Finalize the joint check using only the immutable local post-join snapshot.
The original script passed watch['route'] into a function that expects watch.
No original label loader, prompt creation, worker or training command is called here.
"""
from pathlib import Path
import os,sys,itertools
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R.parent/'src'))
import scope3 as s
import score_post as f
import panel_episode as ep
import paired_monitor as mon
from independent_panels import check, recheck_monitor
STOP='b58e2a6678e022591389b1a0ea3e3e88a9c0bef0875b091b74360c52f4baf9d3'
PIN='e790e0a9e744c3229790d8a0e92deb464a95bb80c6dc76bdd5b16f156478c180'


def checked_route(assessment,watch,detail):
    route=ep.final_report(True,assessment,watch,detail)
    panel=ep.gates.overall(True,all(r['pass_read'] for r in assessment['health'].values()),*assessment['verdict']['separate'],True)
    # Pass the complete record, not its status string, to the original wrapper.
    assert route==mon.final_joint(panel,watch,True)
    return route,panel


def fixture():
    a=mon.locked()
    n=0
    try:
        mon.final_joint('STOP_SCIENTIFIC','MONITOR_PASS',True)
    except TypeError as exc:
        assert 'string indices' in str(exc)
    else:raise AssertionError('failed to reproduce the call mismatch')
    for vec in itertools.product([False,True],repeat=5):
        for route in ('MONITOR_PASS','MODEL_INSTRUMENT_FAIL','STOP_SCIENTIFIC'):
            report={'health':{'test':{'pass_read':vec[-1]}},'verdict':{'separate':list(vec[:4])}}
            result,panel=checked_route(report,{'route':route},{'diagnostic':True})
            assert result==a.overall(panel,route,True)
            n+=1
    return dict(synthetic_joint_states=n,original_typeerror_reproduced=True,real_labels=False,gpu=False)


def resume():
    assert s.LEASE_NO==6 and os.environ['CALIBRATION_STEP']=='measure'
    assert s.hashfile(R/'finish-fixture.json') and s.read(R/'finish-fixture.json')==fixture()
    original=s.check_frozen(R/'cpu-stop-before-join-check.json',STOP)
    ev=f.EV
    assert s.hashfile(f.__file__)==PIN
    assert not (ev/'decision.json').exists()
    assert s.read(s.D/'lease-final.json')['status']=='MEASURE_COMPLETE'
    def unchanged():
        for name,h in original['before'].items():
            assert s.hashfile(s.V3/name)==h,name
        for name,h in s.read(s.V3/'measure-plan.json')['code'].items():
            assert s.hashfile(s.V3/name)==h,name
    unchanged()
    error=original['progress']['technical_failure']
    assert error['code']==1 and error['log_sha']=='ccd3932e689378ad02cab611cb75bc2c2d9215960b829bdc3a75c2adb60e429c'
    s.status('CPU_VERIFICATION',activity='sealed-decision-type-check',formal_steps=384,gpu=False)
    data0=s.read(ev/'work.json')
    edges=data0['pairs']
    index=ep.direction_index({row['qid'] for row in edges.values()},edges)
    outputs=s.read(ev/'panel-readings.json')
    seal=s.read(ev/'seals/outputs.json')
    assert s.idh(edges)==seal['edges'] and seal['bindings']==s.hashfile(ev/'seals/bindings.json')
    joined=s.read(ev/'authorized-join.json')
    assert joined['seal']==s.idh(seal)
    ar=joined['archive']
    data=f.arch.rebuild(ar,edges)
    report=ep.reduction(index,outputs,seal,lambda:data)
    assert s.idh(report['edges'])==seal['predictions']==s.idh(s.read(ev/'panel-edges-unlabeled.json'))
    assert s.idh(report['health'])==seal['instrument']==s.idh(s.read(ev/'instruments.json'))
    assert s.idh(report['verdict'])==s.idh(s.read(ev/'panels.json'))
    m=s.read(f.HROOT/'monitor.json')
    h=s.read(f.HROOT/'people.json');p=s.read(f.HROOT/'program.json')
    a=s.read(ev/'monitor-readings.json')
    assert s.hashfile(ev/'monitor-readings.json')==seal['monitor']
    watch=mon.monitor(m,h,p,a['before'],a['after'],'endpoint')
    assert s.idh(watch)==s.idh(s.read(ev/'monitor.json'))
    alternate=check(index,outputs,data,ar,edges,report,report['health'])
    monitor=recheck_monitor(m,h,p,a['before'],a['after'],watch)
    rows,detail=f.diagnostics(edges,data,report,None,None,data0['notes'])
    assert s.idh(rows)==s.idh(s.read(ev/'judgments.json'))
    route,panel=checked_route(report,watch,detail)
    result=dict(complete=True,route=route,panel_only=panel,independent=alternate,monitor=monitor,diagnostics=detail,
          digests={n:s.hashfile(ev/n)for n in ('seals/bindings.json','seals/outputs.json','monitor.json','panels.json','instruments.json','judgments.json','authorized-join.json')})
    unchanged()
    s.write(ev/'decision.json',result)
    s.write(R/'decision-finish.json',dict(stop=STOP,script=s.hashfile(__file__),fixture=s.hashfile(R/'finish-fixture.json'),
         original=PIN,phase='after initial label join',original_inputs_verified=len(original['before']),extra_model_calls=0,
         original_label_loader_calls=0,panels_unchanged=True,judgments_unchanged=True,monitor_unchanged=True,
         difference="mon.final_joint(panel, watch, True) instead of mon.final_joint(panel, watch['route'], True)",
         at=s.local(),decision=s.hashfile(ev/'decision.json'),cross_check=alternate['official_vs_frozen'],route=route))
    print(s.compact(dict(completed=True,route=route,only_sealed_inputs=True,monitor_verified=monitor['verified'])))


if __name__=='__main__':
    s.clear_devices()
    assert __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
    if sys.argv[1:]==['--fixture']:
        out=fixture()
        s.write(R/'finish-fixture.json',out)
        print(s.compact(out))
    elif sys.argv[1:]==['--from-snapshot']:
        resume()
    else:raise SystemExit('Explicit mode required')
