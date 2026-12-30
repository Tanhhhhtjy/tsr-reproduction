"""Offline gate replay from the allowlisted summary. Runs in a private tree and git archive."""
from pathlib import Path
import sys,os,json,hashlib,math,datetime
A=Path(__file__).resolve().parent;D=A.parent;E=D.parent;J=E/'fit/v5'
def get(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def protocol():
    f=get(A/'freeze-verification.json')
    assert f['history']==421 and f['cpu'] and not f['cuda_access']
    for key,loc in [('d5',D),('v5',J)]:
        p=get(loc/'protocol.json')
        assert sha(loc/'protocol.json')==f[key]==get(loc/'freeze.json')['protocol']
        assert p['state']=='frozen' and p['spec']==f['authority']
        assert all(sha(loc/'src'/s)==h for s,h in p['runtime'].items())
        assert p['objective']['soft']==0 and p['objective']['rho_normalizer']==64
        assert p['lease']['absolute_max']==6 and p['lease']['seconds_max']==2100
        assert math.isclose(sum(p['objective'][s]for s in ('human','program','C','verdict','q_obj_kl','focus_kl','compare_kl','dialogue_kl')),1)
        if key=='v5':assert p['d5']==f['d5'] and p['measurement']['gate_count']==44
    assert sha(J/'analysis/gatecard.py')==get(J/'checks/thresholds.json')['code']
    assert get(J/'checks/v5.json')['data']['events']==650
    assert get(D/'checks/ledger-fixture.json')['real_inference']==0
    return f
def evaluate(s):
    first=s['base_Q'];n=first['both']
    assert n==sum(row['double']for row in first['family'].values())
    assert first['views']==sum(row['views']for row in first['family'].values())
    assert first['mixed_focus']==first['mixed_endings'].get('Focus',0)
    r1={'double>=40':n>=40,'views>=86':first['views']>=86,'CAP<=1':first['cap']<=1,
        'mixed_Focus>=15':first['mixed_focus']>=15,'quorum4>=7':first['family']['quorum4']['double']>=7}
    r2={};r3={}
    if 'post_Q'in s:
        m=s['post_Q']['both']
        r2.update({'post>=40':m>=40,'loss<=1':n<=m+1})
    if 'dual_both'in s:r2.update({'dual_C>=22':s['dual_both']>=22})
    if 'unique_match'in s:
        q=s['unique_match']
        assert len(q['miss'])==q['eligible']-q['follow']
        r2.update({'unique_obedience':q['eligible']>0 and len(q['miss'])==0,'double_E2E>=40':s['e2e_both']>=40})
    for name in ('pair','postb'):
        if name+'_people'not in s:continue
        v=s[name+'_people']
        assert v['correct']<=v['complete']<=48 and 2*v['complete']<=v['valid']<=96
        r3.update({name+'_valid>=94':v['valid']>93,name+'_wrong_marker==0':not v['wrong_marker'],name+'_leak<=1':s[name+'_leak']<2})
        if name=='postb':
            b=s['pair_people']
            r3.update(postb_correct_loss_le1=b['correct']<=v['correct']+1,
                 postb_delta_floor=v['mean_abs_delta']*4>=3*b['mean_abs_delta'],
                 postb_bias_cap=v['mean_abs_bias']<=b['mean_abs_bias']+.05)
    if 'training'in s:
        t=s['training'];assert t['steps']==48 and t['init']!=t['last'] and t['all_state_gpu']
        r3.update(kl_initial_zero=t['initial_KL']==[0,0,0,0],finite=t['finite'])
        target=dict(human=44,program=16,q_obj_kl=6,focus_kl=4,compare_kl=10,dialogue_kl=10,C=7,verdict=3)
        assert all(abs(t['integrated'][k]*100-v)<1e-9 for k,v in target.items())
    return dict(G1=r1,G2=r2,G3=r3)
def live(f):
    s=get(E/'D5_SUMMARY.json');v=get(A/'verified.json')
    assert s==get(D/'summary.json')and sha(D/'summary.json')==sha(E/'D5_SUMMARY.json')
    assert s['protocol']==f['d5'] and s['fit_protocol']==f['v5']and s['source']==sha(A/'verified.json')
    assert s['estimates']==v['estimates'] and s['counts']==v['tapes']
    vals=evaluate(s['estimates'])
    assert vals==v['gates']==s['gates']
    miss={k+'.'+name for k,t in vals.items() for name,x in t.items()if not x}
    assert miss==set(v['failed'])==set(s['failed'])
    yes=not miss
    assert s['verified'] and s['full_handoff_check'] and yes==v['eligible']
    assert s['route']==('FIT_AFTER_CONFIRMED_HANDOFF'if yes else 'STOP_D5')
    assert s['formal_at_decision']==s['external_api']==s['formal_fits_at_gate']==s['panels_at_gate']==0
    assert s['disposable_steps']==(48 if 'training'in s['estimates']else 0) and s['discarded']==bool(s['disposable_steps'])
    order=['blind','extract','pair','postq','postc','postb']
    assert set(s['counts'])==set(order[:len(s['counts'])])
    if yes:
        assert [len(vals[k])for k in ('G1','G2','G3')]==[5,5,11]
        assert not s['unmeasured']and s['discarded']
    else:
        assert get(D/'signals/stop.json')['route']=='STOP_D5'
    for k,x in (('blind',256),('pair',128),('postq',112),('postb',320)):
        if k in s['counts']:assert s['counts'][k]['directions']==x
    t=get(D/'lease-final.json');r=s['resource'];back=t['return_proof']
    assert t==get(D/'resource-ledger.json')and sha(D/'lease-final.json')==r['proof_sha']
    assert t['protocol']==f['d5']and t['exits']==r['own_exit_status']==[0,0]and t['segment']==1
    assert back['confirmed']and back['last']['detached'] and back['last']['donor']and t['full_handoff_check']
    assert back['closed']-t['start']<=2100 and t['both_exited']<=back['free_read']<=back['closed']<=back['upstream_at']
    assert back['upstream_at']-back['closed']<=300 and min(back['memory_at_handoff'],back['last']['gib'])>=220
    for row in back['last']['snapshot']:
        u=row['uuid'];assert (row['pids'] and row['used']>=100*2**20 and not set(row['pids'])&set(t['pids']))
        for p,c,o in zip(row['pids'],back['last']['chains'][u],back['last']['owners'][u],strict=True):assert p==c[0] and o in c
    assert abs(r['gpu_hours']*3600-2*(t['both_exited']-t['start']))<1e-7
    if (A/'closed.json').exists():
        close=get(A/'closed.json')
        assert close['route']==s['route']=='STOP_D5' and close['unused_segments']==list(range(2,7))
        assert close['disposable_steps']==close['formal_steps']==close['real_fit_leases']==close['api']==0
        assert all(sha(E/k)==v for k,v in close['checks'].items())
        tx=get(A/'lease-check-01.json')
        assert tx['signed_ancestors']=={u:[1496511]for u in t['uuid']}
        assert tx['worker_exit']<=tx['dual_clearance'][0]<=tx['dual_clearance'][1]<=tx['closed']<=tx['acknowledged_by_donor']
        assert tx['transport']==sha(A/'transport.py') and tx['authority']=='ad6e536c6bd37d1f3e5f5614e2bc67d42ce659f05dab8a0ec742a86a4fa8d589'
        assert tx['exit']==[0,0]and tx['reason']=='peer_closed' and tx['seconds_server']<2100
        obj=get(A/'g1-breakdown.json'); base=v['estimates']['base_Q']; split=obj['source_counts']
        assert obj['summary']==sha(E/'D5_SUMMARY.json') and obj['verified']==sha(A/'verified.json')
        assert split['both']==base['both'] and 2*split['both']+split['single']==base['views']
        assert split['both']+split['single']+split['none']==48 and sum(obj['view_errors'].values())==96-base['views']
        assert all(base['family'][k]=={c:y[c] for c in ('double','views')}for k,y in obj['by_family'].items())
    return dict(outcome=s['route'],unmet=sorted(miss),disposable_steps=s['disposable_steps'],observed=sum(map(len,vals.values())),gpu_hours=r['gpu_hours'],replay=True)
if __name__=='__main__':
    assert os.getenv('CUDA_VISIBLE_DEVICES')==''
    f=protocol()
    print(json.dumps(f if sys.argv[1:]==['--static']else live(f),sort_keys=True))
