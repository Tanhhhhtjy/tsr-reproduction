"""In-memory-only boundary cases. They do not enter the scientific receipt tree."""
from pathlib import Path
import sys,os,json,copy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import check_delivery as audit,finalize, gates
from base import *
def run():
    clear_devices()
    # One unit below and exactly at each gate.
    first=dict(family={'quorum4':dict(double=7,views=15),'rest':dict(double=33,views=71)},both=40,views=86,cap=1,mixed_focus=15,mixed_endings=dict(Focus=15,none=1))
    h=dict(valid=94,complete=47,correct=32,wrong_marker=0,mean_abs_delta=2.,mean_abs_bias=0.)
    last={**h,'correct':31,'mean_abs_delta':1.5,'mean_abs_bias':.05}
    estimate=dict(base_Q=first,pair_people=h,postb_people=last,post_Q=first,dual_both=22,e2e_both=40,
        pair_leak=1,postb_leak=1,training=dict(steps=48,init='init',last='end',all_state_gpu=True,finite=True,initial_KL=[0]*4,
         integrated=dict(human=.44,program=.16,q_obj_kl=.06,focus_kl=.04,compare_kl=.10,dialogue_kl=.10,C=.07,verdict=.03)),
        unique_match=dict(eligible=82,follow=82,miss=[]))
    g=audit.evaluate(estimate)
    assert list(map(len,g.values()))==[5,5,11]and all(all(z.values())for z in g.values())
    assert g['G1']==gates.g1(40,86,1,15,7) and g['G2']==gates.g2(40,40,22,40,82,82)
    failed=0
    for patch in (dict(pair_leak=2),dict(postb_leak=2),dict(post_Q=dict(both=39)),dict(dual_both=21),dict(e2e_both=39),
                  dict(unique_match=dict(eligible=82,follow=81,miss=['k'])),dict(unique_match=dict(eligible=0,follow=0,miss=[])),
                  dict(postb_people={**last,'valid':93,'complete':46}),dict(postb_people={**last,'wrong_marker':1}),
                  dict(postb_people={**last,'correct':30}),dict(postb_people={**last,'mean_abs_delta':1.499999}),
                  dict(postb_people={**last,'mean_abs_bias':.050001}),dict(training={**estimate['training'],'initial_KL':[1e-12,0,0,0]}),
                  dict(training={**estimate['training'],'finite':False}),dict(base_Q={**first,'cap':2}),
                  dict(base_Q={**first,'mixed_focus':14,'mixed_endings':dict(Focus=14,none=2)})):
        z=audit.evaluate({**estimate,**patch})
        assert not all(all(q.values())for q in z.values())
        failed+=1
    early=audit.evaluate(dict(base_Q={**first,'cap':2}))
    assert not early['G1']['CAP<=1'] and not early['G2'] and not early['G3']
    mock=dict(start='t1',both_gone='t2',free='t3',closed='t4',reclaimed='t5',seconds=1,gpu_hours=0,memory_at_close=220)
    for stop in [True,False]:
        s=dict(estimates={'base_Q':first}if stop else estimate,resource=mock,failed=['G1.CAP<=1']if stop else[],route='STOP_D5'if stop else 'FIT_AFTER_CONFIRMED_HANDOFF',
          protocol='demo',fit_protocol='demo',disposable_steps=0 if stop else 48,unmeasured=['extract']if stop else[])
        output=finalize.describe(s)
        assert s['route']in output and ('未执行'in output)==stop
    return dict(fixtures_only=True,measurements=0,negative_cases=failed,positive_boundaries=21,report_branches=2,early_unmeasured=True)
if __name__=='__main__':print(compact(run()))
