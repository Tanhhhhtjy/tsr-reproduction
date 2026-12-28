"""D0 is a feasibility screen. It never releases a training job."""
import math
from collections import Counter
def exact(gained,lost):
    n=gained+lost
    return sum(math.comb(n,k)for k in range(gained,n+1))/(1<<n)
def first(control,proxy,native,np,gained,lost):
    p=exact(gained,lost)
    p_down=exact(lost,gained)
    have=control>=84 and proxy>=21
    natural=native>=84 and np>=21
    return dict(control_thresholds=have,native_thresholds=natural,changed_to_success=gained,changed_to_failure=lost,
        net=gained-lost,exact_p=p,reverse_p=p_down,stat_gain=p<=.05 and gained>lost,
        reexamine_ce=natural and have and p>.05,passed=bool(have and (natural or (gained>lost and p<=.05))))
def second(family,audited,critical,open_ok,mixed_ok):
    n=sum(family.values())
    spread=len(family)==9 and min(family.values())>=4
    checks=dict(total=n>=54,floor=spread,audit=audited==32 and critical==0,open=open_ok>=14,mixed=mixed_ok>=14)
    return dict(count=n,denominator=72,by_family=family,reviewed=audited,critical=critical,open_pass=open_ok,mixed_pass=mixed_ok,
                checks=checks,passed=all(checks.values()))
def third(total,retained):
    assert 0<=retained<=total
    return dict(retained=retained,n=total,ratio=retained/total if total else None,insufficient=total<12,
        passed=bool(total>=12 and 2*retained>=total))
def route(a,b,c):
    if not a['passed']:
        return 'STOP_G1_SECOND_PASS' if not a['control_thresholds'] else 'STOP_G1_INCONCLUSIVE_GAIN'
    if not b['passed']:return 'STOP_G2_SUPPLY_OR_ROUTE'
    if not c['passed']:return 'STOP_G3_INSUFFICIENT'if c['insufficient']else 'STOP_G3_CORRECTION'
    if a['reexamine_ce']:return 'REVIEW_CE_NECESSITY_ONLY'
    return 'REVIEW_NEXT_STAGE_ONLY'
