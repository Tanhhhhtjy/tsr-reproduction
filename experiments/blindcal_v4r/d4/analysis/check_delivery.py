"""Standard library verifier for the shareable D4 and v4r freeze and D4 result. No corpus access."""
import json,hashlib,sys,math,datetime
from pathlib import Path
D=Path(__file__).resolve().parents[1]; root=D.parent
F=root/'fit/v4r'
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check_freeze(x):
    p=load(x/'protocol.json');r=load(x/'freeze.json')
    assert sha(x/'protocol.json')==r['protocol']and p['spec']==r['spec']
    assert p['runtime']=={q.name:sha(q) for q in sorted((x/'src').iterdir())if q.is_file()and q.suffix in ['.py','.sh','.json']}
    assert p['state']=='frozen'and p['caps']=={'Q':384,'C':64,'B_obj':128,'B_open':224}
    assert p['lease']['seconds_max']==2100 and p['optimizer']['name']=='fused AdamW'and not p['optimizer']['offload']
    assert all(p['objective'][k]==v/100 for k,v in zip(('human','program','q_obj_kl','C','verdict','focus_kl','compare_kl','dialogue_kl'),(42,18,6,8,2,4,10,10)))
    assert not p['objective']['q_ce']and p['objective']['rho_normalizer']==48
    assert all(p['prompts'][k]==hashlib.sha256(v.encode()).hexdigest()for k,v in load(D/'src/prompts.json').items())
    for k,h in p['inputs'].items():
        if (x/k).exists():assert h==sha(x/k),k
    return r['protocol']
def verify_freeze():
    d4=check_freeze(D);v4=check_freeze(F)
    assert load(F/'protocol.json')['d4']==d4 and load(F/'freeze.json')['d4']==d4
    f=load(F/'protocol.json')
    assert f['schedule']['formal_fits']==1 and f['schedule']['steps']==384
    req={'HS2':[[39,81,164,186,184],[39,81,140,138,100]],'HS3':[[36,36,56,46,18]]*2}
    for c,seq in req.items():
        assert [f['quota'][c][x] for x in ('long','short')]==seq
    stats=load(F/'checks/contract.json')
    assert len(stats['parents'])==20 and set(stats['fixture'])>={'postq','postc','postb'}
    assert stats['cpu_only'] and len(stats['Fit']['checked'])==2 and stats['Fit']['reserves']==65
    for row,n in zip(stats['Fit']['checked'],(461,576)):
        assert row['steps']==384 and row['events']['program']==602 and row['events']['human']==1536
        assert row['anchors']==384 and row['events']['q_obj_kl']==n
    assert load(F/'checks/initial.json')==load(F/'checks/dry-layout.json') and load(F/'checks/initial.json')['maximum']<=4096
    assert load(D/'checks/program.json')['overlap']==0 and load(D/'checks/people.json')['no_prior_overlap']
    z=load(D/'analysis/preflight.json')
    assert (z['q_bound'],z['quota'],z['unused'])==(256,1536,65)
    assert z['d4']==d4 and z['fit']==v4
    assert load(D/'analysis/legacy.json')['subset']==dict(views=54,sources=7)
    continuity=load(D/'analysis/continuity.json')
    assert continuity['Q_tokens']==975 and continuity['pins']['d4']==d4 and continuity['pins']['v4r']==v4
    assert (continuity['prior_normalized'],continuity['added'],continuity['merged'])==(719,384,1103)
    assert continuity['program_source_overlap']==0 and continuity['gate_controls']==68 and continuity['marker_cases']==6
    assert continuity['Q_sha']==load(D/'protocol.json')['prompts']['Q']
    assert load(D/'protocol.json')['gates']['G1']==dict(min_double=40,min_correct=86,max_cap=1,min_mixed_focus=14,mixed_n=16)
    assert f['lease']['observe_seconds']==300 and f['lease']['d4_max']==1 and f['lease']['fit_v4r_max']==5
    assert load(F/'checks/panels.json')['tests']==3060
    return d4,v4
def slices(rows):
    for key,n,count in [('style',12,4),('family',8,6),('domain',24,2),('all',48,1)]:
        data=[rows['all']]if key=='all'else list(rows[key].values())
        assert len(data)==count
        for r in data:
            assert r['n']==n==sum(r[k]for k in ('both','one','neither'))
            assert r['views']==n*2==sum(r['endings'].values())
            assert r['correct']==r['both']*2+r['one']==r['endings'].get('correct',0)
            assert r['cap']==r['endings'].get('cap',0)
        for k in rows['all']:
            if isinstance(rows['all'][k],int):assert sum(z[k]for z in data)==rows['all'][k]
def verify_final():
    d4,v4=verify_freeze()
    p=root/'D4_SUMMARY.json'
    assert sha(p)==sha(D/'summary.json')
    r=load(p)
    assert r['protocol']==d4 and r['verified']and r['full_handoff_check']and r['formal_at_decision']==0 and r['discarded']==bool(r['disposable_steps'])
    assert r['external_api_calls']==0 and r['disposable_steps']in (0,48)
    assert r['evidence_index']==sha(D/'analysis/index.json')
    index=load(D/'analysis/index.json')
    for k,h in index.items():
        if (D/k).exists():assert sha(D/k)==h,k
    a=load(D/'analysis/verified.json')
    assert a['estimates']==r['estimates'] and a['gates']==r['gates'] and a['failed']==r['failed']and a['tapes']==r['counts']
    assert r['directions']==sum(z['directions'] for z in a['tapes'].values())
    assert r['tokens']==sum(z['tokens'] for z in a['tapes'].values())
    assert a['tapes']['blind']['directions']==256
    assert all(st['directions']==m for name,m in [('pair',128),('postq',112),('postb',224)] if (st:=a['tapes'].get(name)))
    x=r['pre_slices'];y=r['post_slices'];slices(x)
    t=x['all'];g={'G1':{'double>=40':t['both']>=40,'views>=86':t['correct']>=86,'CAP<=1':t['cap']<=1},'G2':{},'G3':{}}
    z=r['estimates']
    att=load(D/'analysis/attribution.json')
    assert att==r['diagnostics']
    flow=att['blind']['details']['mixed']['all']
    assert sum(flow['routes'].values())==16 and flow['routes']==z['base_Q']['mixed_endings']
    assert flow['routes'].get('Focus',0)==z['base_Q']['mixed_focus']
    g['G1']['mixed_Focus>=14']=flow['routes'].get('Focus',0)>=14
    for stage,result in [('blind',x),('postq',y)]:
        if not result:continue
        sub=att[stage]
        assert sum(sub['errors'].values())==96-result['all']['correct']
        for k,n in result['family'].items():
            assert sub['details']['diagnostic'][k]['correct']==n['correct']
        assert sum(v['views']for v in sub['division'].values())==32
        assert sum(v['correct']for v in sub['division'].values())==sum(result['family'][k]['correct']for k in ('net_packs','studio'))
    if y:
        slices(y);w=y['all'];u=w['both']
        g['G2'].update({'post>=40':u>=40,'loss<=1':t['both']-u<=1})
        if 'dual_both'in z:g['G2']['dual_C>=22']=z['dual_both']>=22
        if 'e2e'in w:
            assert z['dual_both']==sum(y['style'][s]['both_claims']for s in ['dual_back','dual_front'])
            g['G2']['double_E2E>=39']=w['e2e']>=39
    for st in ('pair','postb'):
        if st in a['tapes']:g['G3'][st+'_leak<=1']=z[st+'_leak']<=1
    if 'native'in z:g['G3']['native>=44']=z['native']>=44
    if 'training'in z:
        g['G3'].update(kl_initial_zero=z['training']['initial_KL']==[0]*4,finite=z['training']['finite'])
        assert z['training']['steps']==48==r['disposable_steps'] and z['training']['all_state_gpu']
    assert g==r['gates']
    fail=sorted(k+'.'+u for k,b in g.items()for u,val in b.items()if not val)
    assert fail==sorted(a['failed'])
    if fail:assert r['route']=='STOP_D4' and not a['eligible']
    else:assert len(a['tapes'])==6 and a['eligible'] and r['route']=='FIT_AFTER_CONFIRMED_HANDOFF'
    lease=r['resource']
    assert lease['seconds']<=2100 and lease['available_at_proof']>=220 and lease['full_handoff_check'] and lease['own_exit_status']==[0,0]
    assert math.isclose(lease['gpu_hours']*1800,lease['seconds']) and lease['proof_sha']==index['lease-final.json']
    assert lease['primary_observer_timeout_s']==300 and lease['extra_card_seconds']==0
    raw=load(D/'lease-final.json')
    assert raw==load(D/'resource-ledger.json') and raw['protocol']==d4 and raw['full_handoff_check']==lease['primary_observer_passed']
    assert raw['seconds']==lease['seconds']==raw['both_exited']-raw['start']
    assert raw['segment']==1 and raw['uuid']==lease['uuid'] and raw['mode']=='d4'
    assert lease['available_at_release']>=220 and raw['exits']==[0,0] and len(lease['remaining'])==2
    assert not any([r['formal_fits_at_gate'],r['evaluated_panels_at_gate']])
    assert r['fit_protocol']==v4
    if raw['full_handoff_check']:
        ev=raw['return_proof']
        assert ev['confirmed'] and ev['last']['detached'] and ev['last']['donor']
        assert lease['remaining']==ev['last']['snapshot'] and ev['upstream_delay']==lease['handshake_delay']
        if lease['mode']=='boundary':
            assert all(lease['owner'] in c for cs in ev['last']['chains'].values() for c in cs)
    else:
        ev=load(D/'devices/confirmed-owner.json')
        assert len(ev['confirmations'])==2 and ev['ancestor']==lease['owner'] and ev['assigned']==lease['next']
        assert ev['snapshot']==index['devices/confirm-extra.jsonl']
    assert all(k['pids'] and not set(k['pids'])&set(raw['pids']) for k in lease['remaining'])
    print(json.dumps(dict(stage='D4',route=r['route'],gates=g,formal_fits_before_decision=0,check='pass',sha=sha(p)),sort_keys=True))
if __name__=='__main__':
    if sys.argv[1:]==['--static']:print(verify_freeze())
    else:verify_final()
