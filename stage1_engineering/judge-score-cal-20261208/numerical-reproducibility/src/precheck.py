import math
from common import *
from rules import *
checks={}
def check(label,expr):
    assert expr,label
    checks[label]=True
check('boundary_is_inside',compare_gap(.03,-.01,.03)==dict(outside=False,flip=True,protected_failure=False))
check('outside_flip_is_failure',compare_gap(.030001,-.01,.03)['protected_failure'])
check('outside_to_exact_tie_is_failure',compare_gap(-.04,0.,.03)['protected_failure'])
check('near_zero_to_tie_logged',compare_gap(.01,0,.03)==dict(outside=False,flip=True,protected_failure=False))
r=dict(x=[4],j=1,ids=[220,15],stop='CAP',hash='a',physical='x',full_binding='y')
check('clean_hard_passes',hard(r,[220,15],1,'CAP','a','x',1))
check('token_coordinate_stop_row_mask_predictive_index_individually_protected',not any(hard(r,*args) for args in [[[221,15],1,'CAP','a','x',1],[[220,15],2,'CAP','a','x',1],[[220,15],1,'EOS','a','x',1],[[220,15],1,'CAP','b','x',1],[[220,15],1,'CAP','a','z',1],[[220,15],1,'CAP','a','x',2]]))
check('physical_binding_checks_mask_and_rope',len({layout([4,2],[1,1],[0,1]),layout([4,2],[1,0],[0,1]),layout([4,2],[1,1],[0,0])})==3)
check('teacher_coordinate_must_match',binding(r,'y',1) and not binding(r,'y',2) and not binding(r,'x',1))
check('limits_not_directional_or_pooled',limits_from([dict(g_cache=[0.,0.],g_full=[-.25,.125])]*256)==[.25,.125])
for fun in [lambda:limits_from([]),lambda:compare_gap(float('nan'),0,0)]:
    try:fun()
    except ValueError:continue
    raise AssertionError('invalid evidence permitted')
check('missing_or_nan_rejected',True)
write(D/'checks/cpu-precheck.json',checks)
