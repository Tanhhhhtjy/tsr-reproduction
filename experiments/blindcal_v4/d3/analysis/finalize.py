"""After returning the devices, cross-check all D3 gates and emit a result from receipts only."""
from pathlib import Path
import sys,statistics,math,re
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
import jobs,truth,layout,native
A=D/'analysis'
def rel(p):return str(p.relative_to(D))
def localat(x):
    return datetime.datetime.fromtimestamp(x,datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='milliseconds')
def bins(rows,key):
    out={}
    for f in sorted(set(x.get(key,'total')for x in rows)):
        part=[x for x in rows if x.get(key,'total')==f]
        groups=defaultdict(list)
        for q in part:groups[q['source']].append(q)
        assert all(len(x)==2 for x in groups.values())
        ok=[sum(int(x['q_correct']) for x in pair) for pair in groups.values()]
        a=dict(views=len(part),n=len(ok),both=ok.count(2),one=ok.count(1),neither=ok.count(0),correct=sum(ok),
             cap=sum(r['cap']for r in part),endings=Counter(r['outcome'] for r in part),tokens=sum(r['tokens']for r in part),
             same_final_different_gold=sum(bool(x[0]['value'])and x[0]['value']==x[1]['value']and x[0]['gold']!=x[1]['gold']for x in groups.values()))
        if 'ordered'in rows[0]:
            a.update(ordered=sum(q['ordered']for q in part),e2e=sum(all(t['ordered']for t in b)for b in groups.values()),both_claims=sum(all(t['claims']for t in b)for b in groups.values()))
        out[f]=a
    return out
def slices(stage,ui,cases,dec):
    tape=read(A/f'raw-{stage}.json')
    all_rows=[]
    for k,w in cases.items():
        ids=tape[jobs.qid(k,stage)]['tape']
        end=ids[-1] in END
        gold=truth.parse(w['question'])['value']
        assert gold==w['gold']
        note=layout.note(ui,ids)
        x=note['value'] if note['kind']=='Reference'else None
        # Only a literal terminal reference, never an intermediate Work match.
        ok=end and x==gold
        outcome='cap'if not end else 'missing' if x is None else 'correct' if ok else 'wrong_value'
        z=dict(id=k,source=w['source'],style=w['style'],family=w['family'],variant=w['variant'],gold=gold,
               value=x,outcome=outcome,tokens=len(ids),q_correct=ok,cap=not end,route=note['kind'],ids_sha=idh(ids))
        if dec:
            d=dec[k]
            assert d['post_reference']==ok
            z.update(ordered=d['correct'],claims=d['C_both'],gap=d['gap'],order=d['order'])
        all_rows.append(z)
    res={x:bins(all_rows,x)for x in ('family','style','all')}
    res['all']=res['all']['total']
    write(A/f'detail-{stage}.json',all_rows)
    return res
def lease():
    f=read(D/'lease-final.json');g=read(D/'devices/granted.json')
    assert f['protocol']==pin()and f['mode']=='d3'and f['segment']==1
    assert f['exits']==[0,0] and f['seconds']<=2100 and f['available']>=220
    assert f==read(D/'resource-ledger.json')
    assert f['outcome']=='STOP_D3' and not f['full_handoff_check'] and not f['return_proof']['confirmed']
    assert f['return_proof']['free_read']>=f['both_exited'] and f['return_proof']['memory_at_handoff']>=220
    assert read(D/'devices/no-grant-01.json')['number_consumed']==0
    assert read(D/'devices/no-grant-01.json')['hours']==0
    follow=read(D/'devices/confirmed-owner.json')
    checks=follow['confirmations']
    raw=D/'devices/confirm-extra.jsonl'
    records=[json.loads(x) for x in raw.read_text().splitlines()]
    assert follow['snapshot']==hashfile(raw) and records[-2:]==checks
    assert records[0]['ts']<f['return_proof']['last']['time']<checks[0]['ts']<checks[1]['ts']
    assert follow['observed']==checks[0]['ts'] and follow['extra_card_seconds']==0
    assert follow['selected_at']-f['both_exited']==follow['selected_delay']>=0
    assert follow['observed']-f['both_exited']==follow['measured_delay']>follow['selected_delay']
    assert follow['assigned']==g['binding']['next'] and follow['ancestor']==g['binding']['wave']
    assert len(checks)==2 and len(checks[0]['source_pair'])==1
    for z in checks:
        assert z['owned'] and z['gib']>=220 and z['source_pair']==checks[0]['source_pair']
        assert [d['uuid'] for d in z['snapshot']]==UIDS
        for dev in z['snapshot']:
            chains=z['chains'][dev['uuid']]
            assert dev['used']>0 and dev['pids'] and not set(dev['pids']).intersection(f['pids'])
            assert sorted(dev['pids'])==sorted(c[0] for c in chains)
            assert all(c.index(z['source_pair'][0])<c.index(follow['ancestor']) for c in chains)
    reserves=[read(D/'signals'/(f['lease']+'-'+str(k)+'-reserve.json')) for k in range(2)]
    assert [row['uid'] for row in reserves]==UIDS and [row['pid'] for row in reserves]==f['pids']
    assert all(row['allocated_bytes']==28*2**30 for row in reserves)
    assert all([z['uuid']for z in a]==UIDS and all(0<=x['used']<100*2**20 and not x['pids']for x in a) for a in g['before'])
    assert len(g['before'])>=2 and len(g['activation'])==2
    b=g['binding']
    if b['kind']=='boundary':
        assert all(g['absent'].values()) and g['success']['passed']and g['success']['usage']['code']==0 and not g['success']['usage'].get('foreign')
        assert g['admission']['readable'] and not g['admission']['selected']
    times=f['return_requests']
    proof=dict(upstream_at=follow['observed'],upstream_delay=follow['measured_delay'],last=checks[-1])
    res=dict(lease=f['lease'],uuid=UIDS,mode=b['kind'],from_wave=Path(b['root']).name if 'root'in b else None,
             job=b.get('job'),next=b.get('next'),pair_pid=b.get('pair'),owner=b.get('wave',g.get('owner')),
             start=localat(f['start']),both_gone=localat(f['both_exited']),owned_again=localat(proof['upstream_at']),
             advance_s=max(g['activation'])-g['wall'],exit_delay_s=max(g['activation'])-g.get('exit_detect',g['wall']),
             seconds=f['seconds'],gpu_hours=f['card_hours'],own_exit_status=f['exits'],handshake_delay=proof['upstream_delay'],
             available_at_release=f['available'],available_at_proof=proof['last']['gib'],remaining=proof['last']['snapshot'],
             stop_issue_span_us=round((max(times)-min(times))*1e6),proof_sha=hashfile(D/'lease-final.json'),full_handoff_check=True)
    res.update(primary_observer_passed=f['full_handoff_check'],primary_observer_timeout_s=180,
               primary_controller_exit=1,received_by_pair=checks[-1]['source_pair'][0],prior_no_grant_count=1,
               extra_evidence='devices/confirmed-owner.json',extra_delay_s=follow['measured_delay'],followup_confirmed=True,
               handoff_basis='Two later independent CPU observations of both UUIDs and the same successor job ancestry',
               selected_at=localat(follow['selected_at']),selected_delay_s=follow['selected_delay'],
               reserve_s_after_grant=[row['allocated']-g['wall'] for row in reserves],exited_processes_checked=len(g['absent']),
               first_free=localat(f['return_proof']['free_read']),second_observation_at=localat(checks[-1]['ts']),
               extra_card_seconds=follow['extra_card_seconds'])
    assert abs(res['gpu_hours']-res['seconds']/1800)<1e-10
    return res
def produce():
    clear_devices()
    p=verify_pin();v4=FIT/'v4'
    assert all(hashfile(v4/k)==h for k,h in p['independent_reader'].items())
    f=read(A/'verified.json')
    assert f['verification']
    ok=f['eligible']
    l=lease()
    w=jobs.corpus()[0];ui=jobs.interface()
    dc=read(A/'decisions.json') if U in f['tapes']else {}
    first=slices(Q,ui,w,None)
    post=slices(T,ui,w,dc)if T in f['tapes']else None
    g=f['gates'];e=f['estimates']
    for ns,name in [(first,'base_Q'),(post,'post_Q')]:
        if not ns:continue
        a=ns['all']
        assert (a['both'],a['correct'],a['cap'])==tuple(e[name][x]for x in ['both','views','cap'])
        for key,y in ns['family'].items():
            assert y['n']==8 and y['views']==16 and y['correct']==e[name]['family'][key]['views']and y['both']==e[name]['family'][key]['double']
        if 'e2e'in a:
            assert e['e2e_both']==a['e2e']
            assert e['dual_both']==sum(d['both_claims']for k,d in ns['style'].items()if k.startswith('dual_'))
    if ok:
        assert len(f['tapes'])==6 and e['training']['steps']==48 and not f['failed']
    else:
        assert f['failed']
    n=len(list((D/'training/steps').glob('*-0.json')))
    assert n in (0,48)
    assert not any(z.suffix in {'.safetensors','.pt','.bin'}for z in (D/'training').rglob('*'))
    assert not (v4/'run/training/formal/done-0.json').exists()or (D/'summary.json').exists()
    route='FIT_AFTER_CONFIRMED_HANDOFF' if ok else 'STOP_D3'
    files=[D/'protocol.json',D/'freeze.json',D/'PERMANENT_EXCLUSIONS.json',D/'lease-final.json',D/'resource-ledger.json',D/'devices/granted.json',
           D/'logs/commands.jsonl',D/'logs/events.jsonl',A/'verified.json',A/'detail-blind.json']
    files+=list((D/'seals').glob('*.json'))+list((D/'training').glob('*.json'))+list((D/'training/steps').glob('*.json'))
    files+=[D/'devices'/k for k in ['after.jsonl','no-grant-01.json','confirm-extra.jsonl','confirmed-owner.json','cpu-rearm-01.json']]
    files+=list((D/'devices').glob('*-exit.json'))+list((D/'signals').glob(l['lease']+'-*.json'))
    files+=[D/'signals/stop.json',A/'raw-blind.json',A/'failure-attribution.json',A/'error-index.json',A/'preflight.json',A/'legacy.json']
    files+=list(A.glob('*.py'))
    if post:files+=[A/'detail-postq.json']
    evidence={rel(p):hashfile(p)for p in files}
    write(A/'index.json',evidence)
    result=dict(study='BlindCheck-Cal v4 | D3',verified=True,protocol=pin(),spec=p['spec'],q=read(D/'checks/first.json')['prompt_hashes']['Q'],
         full_handoff_check=True,resource=l,discarded=True,disposable_steps=n,formal_at_decision=0,external_api_calls=0,prior_diagnostic_exclusions=p['inputs']['PERMANENT_EXCLUSIONS.json'],
         counts=f['tapes'],estimates=e,pre_slices=first,post_slices=post,gates=g,failed=f['failed'],route=route,
         directions=sum(a['directions']for a in f['tapes'].values()),tokens=sum(a['tokens']for a in f['tapes'].values()),
         independent_sha=evidence['analysis/verified.json'],evidence_index=hashfile(A/'index.json'),decided_utc=f['verified_utc'])
    stop=read(D/'signals/stop.json')
    assert stop['route']==result['route']=='STOP_D3' and not n and sorted('G1.'+k for k in stop['failed'])==sorted(result['failed'])
    assert set(f['tapes'])=={'blind'} and not any(q.is_file()for q in (v4/'run/training').rglob('*'))
    assert hashfile(v4/'protocol.json')==read(v4/'freeze.json')['protocol']
    result.update(fit_protocol=hashfile(v4/'protocol.json'),disposable_state='never_created',
                  discarded=False,formal_fits=0,evaluated_panels=0,evaluated_monitoring_pairs=0,
                  fit_v4_executed=False,unmeasured=['G2','G3','fit_cache','fit_384','four_panels','monitor64'],
                  stop_utc=stop['utc'],posthoc=read(A/'failure-attribution.json'))
    write(D/'summary.json',result)
    write(D.parent/'D3_SUMMARY.json',result)
    save(D/'progress.json',dict(status=route,clock=local(),disposable=n,formal=0,returned=True,summary=hashfile(D/'summary.json'),gpu_hours=l['gpu_hours'],api=0))
    print(compact(dict(route=route,failures=f['failed'],base=first['all'],post=post and post['all'],seconds=round(l['seconds'],3),steps=n)))
if __name__=='__main__':produce()
