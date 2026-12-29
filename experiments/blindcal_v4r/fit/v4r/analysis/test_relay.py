"""Pure CPU state-transition fixtures. Never invokes a subprocess."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).parent))
import relay as m
assert m.sha(m.J/'protocol.json')==m.PF and m.sha(m.D/'protocol.json')==m.PD
def rec(s,t,i):
    return dict(mode=s,outcome=t,segment=i,seconds=60,exits=[0,0],full_handoff_check=True,available=228,card_hours=60/1800,protocol=m.PF,reason=None)
def sim(stages):
    state='cache'
    for i,t in enumerate(stages,2):state,hook=m.advance(state,i,rec(state,t,i))
    return state
def reject(f,*args):
    try:f(*args)
    except AssertionError:return
    raise AssertionError(args)
pos=[(['SEGMENT_LIMIT','CACHE_FINISHED','TRAINED','SEGMENT_LIMIT','MEASURE_FINISHED'],'done'),
     (['CACHE_FINISHED','TRAIN_PAUSED','TRAINED','MEASURE_FINISHED'],'done'),(['STOP_Q'],'stop'),(['STOP_HUMAN'],'stop')]
for seq,out in pos:assert sim(seq)==out
invalid=[['SEGMENT_LIMIT']*6,['TRAINED'],['CACHE_FINISHED','MEASURE_FINISHED'],['CACHE_FINISHED','TRAINED','TRAINED'],['INCOMPLETE']]
for seq in invalid:reject(sim,seq)
resource=[dict(full_handoff_check=False),dict(exits=[1,0]),dict(seconds=2101),dict(available=175)]
for bad in resource:reject(m.advance,'cache',2,{**rec('cache','CACHE_FINISHED',2),**bad})
good=dict(protocol=m.PD,fit_protocol=m.PF,verified=True,full_handoff_check=True,resource={'own_exit_status':[0,0]},
          route='FIT_AFTER_CONFIRMED_HANDOFF',failed=[],discarded=True,disposable_steps=48,formal_at_decision=0,
          unmeasured=[],gates={k:{'ok':True}for k in ['G1','G2','G3']})
m.check_d4(good)
badrows=[dict(route='STOP_D4'),dict(discarded=False),dict(full_handoff_check=False),dict(failed=['G1']),dict(disposable_steps=0),
         dict(formal_at_decision=1),dict(verified=False),dict(unmeasured=['postc']),dict(protocol=m.PF),dict(fit_protocol=m.PD)]
for key in ('G1','G2','G3'):badrows.append(dict(gates={**good['gates'],key:{'ok':False}}))
for bad in badrows:reject(m.check_d4,{**good,**bad})
print(json.dumps(dict(cpu=True,fixtures_only=True,entry_rejections=len(badrows),entry_pass=1,flows=len(pos),
                      invalid_legs=len(invalid),resource_rejections=len(resource),d4=m.PD,fit=m.PF,
                      relay=m.sha(m.A/'relay.py'),test=m.sha(Path(__file__))),indent=2,sort_keys=True))
