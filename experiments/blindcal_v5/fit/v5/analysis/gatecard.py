"""Portable numeric gate ledger. Reads only the released summary and frozen thresholds.
No code in this script can launch workers, regenerate predictions or open a panel registry.
"""
import json,hashlib,math
from pathlib import Path
from collections import Counter
from operator import ge,gt,le
where=Path(__file__).resolve().parent
def obj(p):return json.loads((where.parent/p).read_bytes())
def digest(p):return hashlib.sha256((where.parent/p).read_bytes()).hexdigest()

def card(summary,panel_plan):
    assert summary['panels_measured'] and summary['formal_steps']==384
    assert summary['independently_checked']['official_vs_frozen']=='agree'
    p=summary['panel_decisions'];m=summary['monitor'];z={'instrument':summary['instruments']}
    entries=[]
    def test(group,key,x,rule,threshold,denominator=None):
        assert rule in ('>=','>','<=') and all(math.isfinite(t) for t in (x,threshold))
        passed={'>=':ge,'>':gt,'<=':le}[rule](x,threshold)
        entries.append(dict(group=group,key=key,observed=x,denominator=denominator,comparison=rule,
                            threshold=threshold,passed=passed))
        return passed
    def passed(group):
        a=[t['passed']for t in entries if t['group']==group];assert a
        return all(a)
    for name,rule in sorted(panel_plan['counts'].items()):
        y=z['instrument'][name]
        assert y['n']==rule[1] and 0<=y['valid']<=y['n']
        n=test('format',name+'_readable',y['valid'],'>=',rule[0],rule[1])
        if y['valid']:
            a=test('format',name+'_min_Z',y['min_Z'],'>=',.50)
            b=test('format',name+'_mean_Z',y['mean_Z'],'>=',.90)
            n=n and a and b
        assert n==y['pass_read']
    plan=panel_plan['closed']
    for name,x in zip(['source_both','dual','discrete','natural'],p['closed'][:4]):
        lo,n=plan[name]
        test('closed',name,x,'>=',lo,n)
    up,down=p['closed'][-2:]
    assert p['closed'][0]==plan['reference']+up-down
    test('closed','net_correct',up-down,'>=',plan['min_net'],192)
    test('closed','exact_one_sided',p['closed_exact_p'],'<=',plan['mcnemar_one_sided_max'])
    plan=panel_plan['public']
    for name,x in zip(['short','near','long','anchors'],p['public'][:4]):
        lo,n=plan[name]
        test('public',name,x,'>=',lo,n)
    for name,x,lo in zip(plan['controls'],p['public'][4:7],plan['strictly_greater_than_05_quantiles']):
        test('public','lower_vs_'+name,x,'>',lo)
    test('public','both_readable',p['public'][7],'>=',*plan['complete'])
    test('public','opposite',p['public'][8],'<=',plan['opposite_max'],272)
    for name,position,field in [('same',0,'same_temperature'),('diverse',4,'diverse_main')]:
        vals=p['pool'][position:position+4];rule=panel_plan[field]
        if name=='same':
            test(name,'two_gaps',vals[0],'>=',*rule['constrained_dual_gap_ge_030'])
            test(name,'opposite',vals[1],'<=',*rule['strict_reversal_le'])
            n,bad=vals[2:]
        else:
            test(name,'strict_same',vals[0],'>=',*rule['strict_same'])
            test(name,'agreement',vals[3],'>=',*rule['consensus'])
            n,bad=vals[1:3]
        test(name,'wide',n,'>=',*rule['wide'])
        assert rule['wide_reversal_max']==0.20
        test(name,'wide_flips',bad,'<=',n//5,n)
    assert [passed(s)for s in ('closed','public','same','diverse')]==p['separate']
    content=all(p['separate'])
    mon='MONITOR_PASS'==m['route']
    if m['route']!='MODEL_INSTRUMENT_FAIL':
        b=m['pooled'];rule=panel_plan['endpoint']
        for key,x,op,bound in [('loss',b['loss'],'<=',rule['max_lost']),
                          ('net',b['gain']-b['loss'],'>=',rule['net_gain_min']),
                          ('strict_same_change',b['same_delta'],'>=',rule['strict_same_gain_min'] if b['same_before']<50 else max(0,52-b['same_before'])),
                          ('both_right_change',b['both_correct_delta'],'>=',rule['both_right_gain_min']),
                          ('both_wrong_change',b['both_wrong_delta'],'<=',rule['both_wrong_growth_max']),
                          ('program_compatible_change',m['stats']['program']['compatible_delta'],'>=',-rule['compatible_loss_max'])]:
            test('monitor',key,x,op,bound)
        assert mon==passed('monitor')
    else:assert m['route']=='MODEL_INSTRUMENT_FAIL'
    healthy=passed('format') and m['route']!='MODEL_INSTRUMENT_FAIL'
    route=('MODEL_INSTRUMENT_FAIL' if not healthy else 'REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'if content and mon else 'STOP_SCIENTIFIC')
    assert route==summary['route']
    groups={n:passed(n)for n in ('format','closed','public','same','diverse')}
    groups['monitor']=mon
    return dict(entries=entries,groups=groups,n=len(entries),route=route,unmet=[i['group']+'/'+i['key']for i in entries if not i['passed']],
        interpretation='Signed differences are fractions of one. A wide reversal count is bounded by floor(wide/5). Missing wide samples fail the separate count gate.')
# Original thresholds from signed v3r aggregate plan. v5 has a conditional endpoint consistency floor.
PANEL_PLAN={'action': 'all required, no score trade. Passing authorizes review only', 'closed': {'discrete': [84, 96], 'dual': [84, 96], 'mcnemar_one_sided_max': 0.05, 'min_net': 22, 'natural': [42, 48], 'reference': 100, 'source_both': [168, 192]}, 'counts': {'anchor': [8, 8], 'closed': [730, 768], 'diverse': [367, 386], 'pool': [599, 630], 'public': [518, 544]}, 'diverse_main': {'additional_brief_reporting_only': 108, 'consensus': [29, 39], 'different_source_reporting_only': 169, 'strict_same': [116, 193], 'wide': [78, 193], 'wide_reversal_max': 0.2}, 'endpoint': {'both_right_gain_min': 0, 'both_wrong_growth_max': 2, 'compatible_loss_max': 3, 'max_lost': 4, 'n_human': 32, 'n_program': 32, 'net_gain_min': 0, 'source': 'paired_monitor.py and signed PairCal endpoint', 'strict_same_gain_min': 3}, 'instrument_T3': 'native T1 six-digit mass min .50 and mean .90 separately', 'public': {'anchors': [8, 8], 'bootstrap_n': 10000, 'bootstrap_seed': 20261130, 'complete': [259, 272], 'controls': ['raw_D', 'Cal_D', 'paired_raw'], 'long': [141, 165], 'near': [47, 69], 'opposite_max': 54, 'short': [61, 107], 'strictly_greater_than_05_quantiles': [0.0, -0.08, -0.03]}, 'same_temperature': {'constrained_dual_gap_ge_030': [6, 10], 'strict_reversal_le': [157, 315], 'wide': [63, 315], 'wide_reversal_max': 0.2}}
def compute():
    assert digest('protocol.json')==obj('freeze.json')['protocol'] and PANEL_PLAN==obj('checks/thresholds.json')['thresholds']
    cfg=obj('protocol.json')
    assert cfg['measurement']['same']=='before<50: delta>=3; otherwise after>=52 AND delta>=0'
    top=where.parents[2]/'FIT_V5_SUMMARY.json'
    s=top.read_bytes()
    z=card(json.loads(s),PANEL_PLAN)
    return {**z,'signed_summary_sha256':hashlib.sha256(s).hexdigest(),'protocol':digest('protocol.json'),'original_measure_sha256':'77072c2312633b412d8fa0ed98006b94b4e7a213d665b2dc0e1b228f7d116ecd'}
if __name__=='__main__':
    assert __debug__
    data=compute()
    raw=(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    dest=where/'gatecard.json'
    if dest.exists():assert dest.read_bytes()==raw
    else:dest.write_bytes(raw)
    print(json.dumps({k:data[k]for k in ('route','groups','n','unmet')}))
