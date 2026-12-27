"""Pure proposal: verified receipt summaries in, one next action out. Never launches jobs."""
import json
import sys
from pathlib import Path

def order(d):
    return d['agree'] >= 232

def length(d):
    return d['short_ok'] >= 65 and d['near_ok'] >= 49 and d['long_ok'] >= 146

def instrument(d):
    return d['min_z'] >= .5 and d['mean_z'] >= .9

def public(d):
    assert 0 <= d['short_ok'] <= 118 and 0 <= d['long_ok'] <= 172 and 0 <= d['near_ok'] <= 74
    assert d['ok']==d['short_ok']+d['long_ok'] and 0<=d['agree']<=290
    return instrument(d) and d['gain_lo'] > 0 and order(d) and length(d)

def complementary(o,l):
    if not o or not l: return False
    return (instrument(o) and instrument(l) and min(o['gain_lo'],l['gain_lo'])>0
            and order(o) and not length(o) and length(l) and not order(l))

def concentrated(d):
    errors=290-d['ok']; flips=290-d['agree']
    return (0<d['low_n']<=101 and errors>0 and flips>0
            and 2*d['low_errors']>=errors and 2*d['low_flips']>=flips)

def selective_qualified(q):
    return (q['kept']>=232 and q['kept_short']>=83 and q['kept_long']>=121
            and 5*q['kept_ok']>=4*q['kept'] and 100*q['kept_short_ok']>=55*q['kept_short'])

def retention(records):
    assert set(records)=={'IFEval','GSM8K'}
    for r in records.values():
        assert r['lo']<=r['point']<=r['hi']
    if any(r['hi'] < -.05 or max(r['empty_gain_lo'],r['refusal_gain_lo'])>.05 for r in records.values()):
        return 'loss'
    if any(r['lo'] < -.05 for r in records.values()):
        return 'inconclusive'
    return 'pass'

def transfer(t):
    return t['equal_ba']>=.65 and t['equal_lo']>.50 and t['short_ok']>=4

def action(s):
    if s.get('shared_blocker'):return ['BLOCK_SHARED',s['shared_blocker']]
    arms=s.get('arms',{})
    repair=s.get('repair_parent')
    assert repair in {None,'O','L','OL'}
    def inspect(name,can_repair):
        r=arms.get(name)
        if r is None:return ['FIT_PUBLIC',name]
        if r.get('invalid'):return None
        d=r['dev']; passed=public(d)
        if instrument(d) and concentrated(d) and 'selective' not in r:return ['MEASURE_SELECTIVE',name]
        if not passed:return None
        if 'retention' not in r:return ['GEN_GUARD',name]
        g=retention(r['retention'])
        if g=='loss' and can_repair and repair in (None,name):
            if repair is None:return ['REGISTER_REPAIR',name]
            return inspect('R',False)
        if g!='pass':return None
        # Champion is determined without opening any 4o-derived outcome.
        champ=s.get('sealed')
        if champ is None:return ['SEAL',name]
        assert champ==name
        if 'tsr' not in r:return ['TSR_ONCE',name]
        # Exactly the same non-training diagnosis is run on either TSR outcome.
        if 'xfer' not in r:return ['TRANSFER_AUDIT',name]
        return ['GROUP_PASS_REVIEW' if transfer(r['tsr']) else 'GROUP_TRANSFER_LIMIT',name]
    for name in ['O','L','OL']:
        if name=='OL' and not complementary(arms.get('O',{}).get('dev'),arms.get('L',{}).get('dev')):continue
        a=inspect(name,True)
        if a:return a
    if any(r.get('invalid') for r in arms.values()):
        return ['GROUP_TECHNICAL_INCOMPLETE','independent eligible arms exhausted; isolate unmeasured mechanisms']
    return ['GROUP_FRONTIER_REVIEW','all eligible mechanisms exhausted']

def guarded_action(state):
    decision=action(state)
    # Missing resource ledger is allowed only in a pure dry-run example.
    if 'budget' not in state:
        if state.get('live'):return ['BLOCK_SHARED','missing live resource ledger']
        return decision
    b=state['budget']
    if decision[0] in {'FIT_PUBLIC','GEN_GUARD','TSR_ONCE','TRANSFER_AUDIT'}:
        if b['api_calls']!=0 or b['gpu_cards']!=1:
            return ['BLOCK_SHARED','resource envelope mismatch']
        if decision[0]=='FIT_PUBLIC' and b['fits_started']>=4:
            return ['BLOCK_SHARED','four fit slots consumed']
        if decision[0]=='TSR_ONCE' and b['tsr_openings']>=1:
            return ['BLOCK_SHARED','TSR already opened; reconcile existing receipt']
        forecast=b['next_gpu_hours']
        if min(b['gpu_hours_used'],forecast)<0 or b['gpu_hours_used']+forecast>40:
            return ['BLOCK_SHARED','GPU-hour envelope']
    return decision

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('usage: route.py STATE.json')
    print(json.dumps(guarded_action(json.loads(Path(sys.argv[1]).read_bytes())),ensure_ascii=False))
