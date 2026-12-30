"""Portable standard-library verification. Neither authorization nor GPU/data access."""
import math,hashlib,json,sys
from pathlib import Path
A=Path(__file__).resolve().parent;J=A.parent;E=J.parents[1]
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sanity_lease(v):
    legs=v['all_legs'];assert 1<=len(legs)<=6 and len(set(v['uuids']))==2
    assert legs[0]['mode']=='d5' and legs[0]['outcome']=='D5_AUDIT'
    last=None;part='cache'
    for pos,r in enumerate(legs,1):
        assert pos==r['segment'] and r['exit']==[0,0]and r['free_gib']>=220 and r['handoff_gib']>=220
        assert 0<r['seconds']<=2100 and abs(r['gpu_hours']*1800-r['seconds'])<1e-6
        assert r['start']<r['end']<=r['assigned']and (last is None or last<=r['start'])
        last=r['assigned']
        assert r['method']=='socket' and r['owner'] and all(isinstance(x,int) for x in r['owner'])
        s=r['socket'];assert s['peer']>1 and s['ready']<=r['start']==s['go']
        assert r['end']<=s['idle']<=s['closed']<=r['assigned'] and s['hold']<=2100
        assert r['handback_wait']<=300 and s['edge']=='wave8_socket'
        if pos>1:
            assert r['mode']==part
            part={'SEGMENT_LIMIT':part,'STOP_Q':'stop','STOP_HUMAN':'stop','CACHE_FINISHED':'train','TRAIN_PAUSED':'train',
                  'TRAINED':'measure','MEASURE_FINISHED':'done'}[r['outcome']]
    if part=='train'and v['state']=='stop':assert legs[-1]['outcome']=='CACHE_FINISHED';part='stop'
    assert part==v['state']and abs(sum(t['gpu_hours']for t in legs)-v['gpu_hours'])<1e-10
    assert abs(v['gpu_hours']-legs[0]['gpu_hours']-v['hours_not_including_D5'])<1e-10
def gate(d):
    q=d['controls']['Q'];h=d['controls']['human'];u=d['training']
    assert q['passed']and q['n']==624 and q['eligible']==sum(q['family'].values())>=500
    assert len(q['family'])==13 and min(q['family'].values())>=24
    assert h['initial_denominator']==1536 and h['valid']>=1383 and h['anchors']>=1152
    assert d['formal_steps']==u['optimizer_steps']==384 and u['audited_receipts']==768 and d['fit_count']==1
    assert d['initial_kl']==dict(q_obj_kl=0,focus=0,compare=0,dialogue=0)
    for name,pct in dict(human=44,program=16,q_obj_kl=6,claim=3,extract=7,focus=4,compare=10,dialogue=10).items():
        assert abs(u['terms'][name]['mass']*100-pct)<1e-8
    assert u['last']==d['digest'] and d['stages']['postq']['n']==739 and d['stages']['postb']['n']==2680
    assert d['panels_measured'] and d['monitor_measured']
    inst=True
    for part,n,floor in [('anchor',8,8),('closed',768,730),('public',544,518),('pool',630,599),('diverse',386,367)]:
        row=d['instruments'][part]
        assert row['n']==n and 0<=row['valid']<=n
        ok=row['valid']>=floor and row['min_Z']>=.5 and row['mean_Z']>=.9
        assert ok==row['pass_read'];inst&=ok
    a=d['panel_decisions'];closed,public,pool=a['closed'],a['public'],a['pool']
    n,dual,discrete,natural,gain,loss=closed
    assert n==100+gain-loss and gain<=92 and loss<=100
    p=sum(math.comb(gain+loss,x)for x in range(loss+1))/2**(gain+loss)
    assert abs(a['closed_exact_p']-p)<1e-14
    c=n>=168 and dual>=84 and discrete>=84 and natural>=42 and gain-loss>=22 and p<=.05
    sh,near,long,anchors,lo_raw,lo_cal,lo_frozen,valid,flips=public
    pub=sh>=61 and near>=47 and long>=141 and anchors==8 and min(lo_raw,lo_cal+.08,lo_frozen+.03)>0 and valid>=259 and flips<=54
    span,rev,wide,wr,same,vwide,vwr,agree=pool
    s=span>=6 and rev<=157 and wide>=63 and wr*5<=wide
    v=same>=116 and vwide>=78 and vwr*5<=vwide and agree>=29
    assert [c,pub,s,v]==a['separate'] and a['gates']==[c,pub,s and v]
    assert a['public_correct']==sh+long and a['public_detail']['n']==272
    for detail,den in [(a['pool_detail'],315),(a['diverse']['default'],193),(a['closed_detail'],384),(a['public_detail'],272)]:
        assert sum(detail[u] for u in ('strict_same','ties','flips','invalid'))==detail['n']==den
    mon=d['monitor']
    if mon['route']=='MODEL_INSTRUMENT_FAIL':overall='MODEL_INSTRUMENT_FAIL'
    else:
        m=mon['pooled'];prog=mon['stats']['program']['compatible_delta']
        same=(m['same_delta']>=3 if m['same_before']<50 else m['same_delta']>=0 and m['same_before']+m['same_delta']>=52)
        check=(same and m['gain']>=m['loss']and m['loss']<=4 and m['both_correct_delta']>=0 and m['both_wrong_delta']<=2 and prog>=-3)
        assert check==mon['passed']==(mon['route']=='MONITOR_PASS')
        overall='MODEL_INSTRUMENT_FAIL'if not inst else 'REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'if all((c,pub,s,v,check))else 'STOP_SCIENTIFIC'
    assert overall==d['route']
    return dict(closed=c,public=pub,same_pool=s,diverse=v,monitor=mon['route'],instrument=inst,route=overall)
def main():
    p=E/'FIT_V5_SUMMARY.json';d=read(p)
    assert sha(J/'protocol.json')==d['protocol'] and sha(E/'d5/protocol.json')==d['d5']
    assert d['d5_result']==sha(E/'D5_SUMMARY.json')
    assert d['api_calls']==0 and sha(A/'resource.json')==d['resource']and sha(A/'index.json')==d['archive_index']
    ledger=read(A/'resource.json');sanity_lease(ledger)
    cmd=sys.argv[1:]
    assert cmd in ([],['--public-archive'])
    archive=cmd==['--public-archive']
    if archive:assert not (J/'run').exists() and not (J/'private').exists()
    for k,h in read(A/'index.json').items():
        if archive and not (J/k).exists():continue
        assert (J/k).is_file() and sha(J/k)==h,k
    if d['fit_admitted']:
        c=d['continuity'];assert c['offsets'][0]==0 and c['offsets']==sorted(set(c['offsets'])) and c['inference_trainable']==0
        assert c['checked']==sha(A/'train-chain.json')
        assert all(sha(A/(k+'.json'))==h for k,h in d['observation_only'].items())
        assert d['overall_passed']==(d['route']=='REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY')
        assert ledger['state']=='done'
        check=gate(d)
    else:
        assert not d['fit_count']and not d['formal_steps']and not d['panels_measured']and not d['monitor_measured']
        assert d['route']=='STOP_FIT_ADMISSION'
        check=dict(route=d['route'],block=d['block'])
    print(json.dumps(dict(scope='aggregate gates' if archive else 'full private index and gates',check=check,sha=sha(p),leases=len(ledger['all_legs']),gpu_hours=ledger['gpu_hours']),sort_keys=True))
if __name__=='__main__':main()
