from fractions import Fraction as F
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

SRC=Path(__file__).resolve().parent
sys.path.insert(0,str(SRC))
from calibrate import pool, trace, sweep, winner, measure

OUT=SRC.parent
PROJECT=OUT.parents[1]
FORMAL=OUT.parent/'judge-stage1-20261119/formal'
PROTOCOL=PROJECT/'analysis/judge-sp-20261120/protocol.json'
PROTOCOL_HASH='4cb44d059e86ebe2367d04c0abc9936d74836d41ad47895c4802c22192722724'
PIN='0a1b674a57840314469cccdeaf2afd4bb6b371fde1790b333e4fd15bd0033f81'


def checked(path, digests):
    blob=path.read_bytes()
    digests[str(path.relative_to(PROJECT))]=sha256(blob).hexdigest()
    return json.loads(blob)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, data):
    def exact(x):
        if isinstance(x,F):return str(x)
        raise TypeError(type(x).__name__)
    blob=(json.dumps(data,default=exact,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()
    with NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(blob);f.flush();os.fsync(f.fileno())
            try:os.link(tmp,path)
            except FileExistsError:
                if path.read_bytes()!=blob:raise ValueError('existing file differs: '+str(path))
        finally:tmp.unlink(missing_ok=True)


def aligned(row,score,pin):
    rid=row['row'];cs=row['candidates'];es=score['entries']
    if (score['pin']!=pin or rid!=score['row'] or not cs or score['default']!=row['default']
            or cs[0]['id']!=row['default'] or [c['id'] for c in cs]!=[e['id'] for e in es]):
        raise ValueError(f'wrong row, pin, Default or slot sequence on row {rid}')
    for c,e in zip(cs,es):
        ps=e['prob'];s=e['expected']
        if (not isinstance(c['text'],str) or len(c['text'])>2500 or c['text'].strip()==row['rejected'].strip()
                or e['digit_ids']!=[16,17,18,19,20] or len(ps)!=5
                or not all(math.isfinite(p) and 0<=p<=1 for p in ps) or not math.isfinite(s)):
            raise ValueError(f'invalid candidate or score on row {rid}')
        # Mirror the archived binary64 summation before lifting the stored binary64 into Q.
        expected=0.0
        for k,p in enumerate(ps,1):expected+=k*p
        if expected!=s:raise ValueError(f'expected score differs from the stored distribution on row {rid}')
    slots=pool([c['id'] for c in cs],[c['text'] for c in cs],[e['expected'] for e in es])
    if slots[winner(slots,0)].name!=score['j1']:
        raise ValueError(f'lambda=0 endpoint mismatch on row {rid}')
    return slots


def load_inputs():
    hashes={};p=checked(PROTOCOL,hashes)
    if digest(PROTOCOL)!=PROTOCOL_HASH or p['stage_A_lambda_calibration']['development_length_safety_band_characters']!=75:
        raise ValueError('unexpected locked protocol')
    pin=checked(FORMAL/'holdout-pin.json',hashes)
    hold=checked(FORMAL/'holdout.json',hashes)
    prov=checked(FORMAL/'j1/provenance.json',hashes)
    if pin!=PIN or prov['pin']!=pin or hashes[str((FORMAL/'holdout.json').relative_to(PROJECT))]!=pin:
        raise ValueError('not the pinned Stage-1 score pool')
    ids=hold['holdout'];rows=hold['rows']
    if len(ids)!=300 or len(set(ids))!=300 or [r['row'] for r in rows]!=ids:raise ValueError('holdout row mismatch')
    pools=[]
    for row in rows:
        s=checked(FORMAL/'j1'/f"{row['row']}.json",hashes)
        pools.append(aligned(row,s,pin))
    return ids,pools,hashes,hold['rebuild']['run_id']


def with_decimal(metrics):
    return {**metrics,'decimal_approximation':{k:float(v) for k,v in metrics.items() if isinstance(v,F)}}


def main():
    ids,pools,hashes,run_id=load_inputs()
    paths=[trace(s) for s in pools]
    intervals,chosen=sweep(pools,paths)
    locked=None if chosen is None else chosen['value']
    rows=[];selected_total=0
    for rid,slots,path in zip(ids,pools,paths):
        chosen_at=None if locked is None else winner(slots,locked)
        if chosen_at is not None:selected_total+=slots[chosen_at].length
        evidence=[]
        for i,knot in enumerate(path):
            left=None if i==0 else path[i-1].right
            effective=(left is not None and left!=knot.at) or knot.at!=knot.right
            evidence.append(dict(x=knot.x,pairs=knot.pairs,at=knot.at,right=knot.right,effective=effective))
        last_active=next((e for e in reversed(evidence) if e['effective']),None)
        limit=path[-1].right
        if (last_active['right'] if last_active else path[0].right)!=limit:
            raise ValueError('wrong winner beyond last effective row crossing')
        sc=None if chosen_at is None else slots[chosen_at]
        rows.append(dict(row=rid,default=slots[0].name,slots=[dict(id=s.name,unicode_length=s.length,
            excess_characters=s.excess,raw_expected=s.score,raw_binary64_hex=float(s.score).hex()) for s in slots],
            zero=slots[path[0].at].name,large_lambda=slots[limit].name,selected=None if sc is None else sc.name,
            adjusted_at_lock=None if sc is None else sc.score-locked*sc.excess/1000,
            last_effective_breakpoint=None if last_active is None else last_active['x'],knots=evidence))
    n=len(ids);d_sum=sum(s[0].length for s in pools)
    r_sum=sum((F(sum(c.length for c in s),len(s)) for s in pools),F(0))
    if chosen and chosen['metrics']!=measure(selected_total,n,d_sum,r_sum,75):raise ValueError('sweep vs direct selected lengths mismatch')
    zero=with_decimal(intervals[0]['point'])
    locked_metrics=None if chosen is None else with_decimal(chosen['metrics'])
    code={p.name:digest(p) for p in sorted(SRC.glob('*.py'))}
    save(OUT/'input-hashes.json',dict(sha256=hashes,run_id=run_id,formal_pin=PIN,
        data_scope='Stage-1 frozen holdout, readout provenance and 300 full-pool score records only'))
    save(OUT/'code-hashes.json',dict(sha256=code,python=sys.version))
    save(OUT/'row-evidence.json',dict(holdout_pin=PIN,indexing='pair endpoints and winners index the original zero-based slots; right is the next open interval (last: terminal ray)',rows=rows))
    save(OUT/'global-intervals.json',dict(partition='all nonnegative distinct pair intersections, including inactive crossings, plus zero',
        representation='exact rational strings; point at x, open_right between x and next; next null denotes excluded ray',knots=intervals))
    save(OUT/'length-summary.json',dict(rows=n,slots=sum(map(len,pools)),mean_default=F(d_sum,n),mean_uniform_random=r_sum/n,
        mean_uniform_random_weighting='uniform within each row, then uniform across the 300 rows',
        zero=zero,locked=locked_metrics,terminal_ray_diagnostic=with_decimal(intervals[-1]['open_right'])))
    span=None if chosen is None else chosen['interval']
    result=dict(stage='A',status='STOP_NO_FEASIBLE_FINITE_INTERVAL' if chosen is None else 'LOCKED',
        rule=None if chosen is None else chosen['kind'],lambda_exact=locked,lambda_approx=None if locked is None else float(locked),
        open_interval_exact=span,open_interval_approx=None if span is None else list(map(float,span)),
        zero_feasible=zero['feasible'],zero=zero,locked=locked_metrics,band=75,rows=n,slots=sum(map(len,pools)),
        distinct_global_knots=len(intervals),eligible_finite_intervals=len(intervals)-1,
        feasible_finite_intervals=sum(s['next'] is not None and s['open_right']['feasible'] for s in intervals),
        earlier_eligible_feasible=sum(s['next'] is not None and s['next']<=span[0] and s['open_right']['feasible']
                                      for s in intervals) if span else None,
        numerical_convention='exact rational arithmetic on archived IEEE-754 binary64 scores and original Unicode code-point counts',
        protocol_sha256=PROTOCOL_HASH,stage1_holdout_sha256=PIN,run_id=run_id,
        health=dict(zero_raw_j1_rows=n,terminal_j1lc_rows=n,raw_score_and_excess_monotone_rows=n,
                    infinite_ray_eligible=False,positive_isolated_point_eligible=False),
        evidence_sha256={name:digest(OUT/name) for name in ('input-hashes.json','code-hashes.json','row-evidence.json','global-intervals.json','length-summary.json')})
    save(OUT/'lambda.json',result)
    print(json.dumps({k:result[k] for k in ('status','lambda_exact','open_interval_exact','locked','zero','distinct_global_knots')},default=str),flush=True)


if __name__=='__main__':main()
