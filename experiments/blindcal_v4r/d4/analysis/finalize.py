"""After returning the devices, cross-check all D4 gates and emit a result from receipts only."""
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
    for z in all_rows:
        z['domain']='tag' if z['family'] in ('quorum4','odd3','unless_mutex') else 'arithmetic'
    res={x:bins(all_rows,x)for x in ('family','style','domain','all')}
    res['all']=res['all']['total']
    write(A/f'detail-{stage}.json',all_rows)
    return res
def lease():
    f=read(D/'lease-final.json');g=read(D/'devices/granted.json')
    assert f['protocol']==pin()and f['mode']=='d4'and f['segment']==1
    assert f['exits']==[0,0] and f['seconds']<=2100 and f['available']>=220
    assert f==read(D/'resource-ledger.json')
    assert f['outcome'] in ('STOP_D4','D4_AUDIT') and not f['reason']
    assert all([z['uuid']for z in a]==UIDS and all(0<=x['used']<100*2**20 and not x['pids']for x in a) for a in g['before'])
    assert len(g['before'])>=2 and len(g['activation'])==2
    b=g['binding']
    if b['kind']=='boundary':
        assert all(g['absent'].values()) and g['success']['passed']and g['success']['usage']['code']==0 and not g['success']['usage'].get('foreign')
        assert g['admission']['readable'] and not g['admission']['selected']
        assert b['next']!=['train',0]and Path(b['root']).name in ('wave5_full_meta','wave6_ungated')
    times=f['return_requests']
    primary=f['return_proof'];assert primary['closed'] and primary['memory_at_handoff']>=220
    assert f['full_handoff_check']==primary['confirmed']
    if primary['confirmed']:
        proof=primary
        assert proof['last']['donor']and proof['last']['detached']
    else:
        extra=read(D/'devices/confirmed-owner.json')
        assert extra['assigned']==b['next'] and extra['ancestor']==b['wave']
        records=D/'devices/confirm-extra.jsonl'
        assert extra['snapshot']==hashfile(records)
        follow=extra['confirmations'];assert [json.loads(t) for t in records.read_bytes().splitlines()][-2:]==follow
        assert follow[1]['source_pair']==follow[0]['source_pair'] and all(r['owned'] for r in follow)
        assert follow[0]['ts']==extra['observed'] and extra['extra_card_seconds']==0
        proof=dict(upstream_at=extra['observed'],upstream_delay=extra['measured_delay'],last=follow[-1])
    assert proof['upstream_at']>=f['both_exited'] and proof['last']['gib']>=220
    snapshot=proof['last']['snapshot']
    assert [s['uuid'] for s in snapshot]==UIDS
    for device in snapshot:
        assert device['used']>=100*2**20 and device['pids'] and not set(device['pids'])&set(f['pids'])
        chain=proof['last']['chains'][device['uuid']]
        assert sorted(c[0] for c in chain)==sorted(device['pids'])
        if b['kind']=='boundary':
            assert all(b['wave'] in c for c in chain)
    reserves=[read(D/'signals'/(f['lease']+'-'+str(k)+'-reserve.json')) for k in range(2)]
    assert [row['uid'] for row in reserves]==UIDS and [row['pid'] for row in reserves]==f['pids']
    assert all(row['allocated_bytes']==28*2**30 for row in reserves)
    res=dict(lease=f['lease'],uuid=UIDS,mode=b['kind'],from_wave=Path(b['root']).name if 'root'in b else None,
             job=b.get('job'),next=b.get('next'),pair_pid=b.get('pair'),owner=b.get('wave',g.get('owner')),
             start=localat(f['start']),both_gone=localat(f['both_exited']),owned_again=localat(proof['upstream_at']),
             advance_s=max(g['activation'])-g['wall'],exit_delay_s=max(g['activation'])-g.get('exit_detect',g['wall']),
             seconds=f['seconds'],gpu_hours=f['card_hours'],own_exit_status=f['exits'],handshake_delay=proof['upstream_delay'],
             available_at_release=f['available'],available_at_proof=proof['last']['gib'],remaining=snapshot,
             stop_issue_span_us=round((max(times)-min(times))*1e6),proof_sha=hashfile(D/'lease-final.json'),full_handoff_check=True,
             primary_observer_passed=f['full_handoff_check'],primary_observer_timeout_s=300,extra_card_seconds=0,
             reserve_s_after_grant=[row['allocated']-g['wall'] for row in reserves],exited_processes_checked=len(g.get('absent',{})),
             first_free=localat(primary['free_read']) if primary['free_read'] else None,
             observed_pids=[e['pids']for e in snapshot])
    assert abs(res['gpu_hours']-res['seconds']/1800)<1e-10
    return res

def details(stage,w,h,train):
    # Only view tags, numerical categories and aggregate counts leave the protected evidence directory.
    z=read(D/'seals'/(stage+'-notes.json'));data=read(A/f'detail-{stage}.json')
    checks={};errors=[];divs=defaultdict(Counter)
    for row in data:
        k=row['id'];t=z[k];question=w[k]['question']
        assert row['route']==t['kind']
        f=row['family'];hit=row['q_correct']
        error=None
        if not hit:
            error=('CAP' if row['cap'] else 'not_reference/'+t['kind'] if t['kind']!='Reference' else 'other_value')
        if f in ('net_packs','studio'):
            a,b,size=map(int,re.findall(r'\d+',question))
            n=a+b if f=='studio' else a-b
            q,r=divmod(n,size)
            gold=q+int(bool(r))+(2 if f=='studio'else 0)
            assert int(row['gold'])==gold
            rem='r0'if not r else 'r1'if r==1 else 'r2plus'
            divs[rem]['views']+=1;divs[rem]['correct']+=int(hit)
            if not hit and row['value']==str(gold+(1 if not r else -1)):
                error='extra_container_exact' if not r else 'one_short_not_exact'
        if f=='courier':
            a,b,*xs=map(int,re.findall(r'\d+',question))
            accepted=[x for x in xs if x%2 and x>b]
            assert row['gold']==str(a*len(accepted))
            if not hit and row['value']==str(a*sum(accepted)):error='credit_by_sum_not_count'
        if error:errors.append(dict(id=k,mode=error,style=row['style'],family=f,source=row['source']))
    assert len(errors)==sum(not r['q_correct'] for r in data)
    write(A/f'errors-{stage}.json',errors)
    for name,group in [('diagnostic',w),('mixed',h)]+([('training_side',train)] if stage==Q else []):
        groupstats={}
        for key in sorted({'all'}|{r.get('family','open')for r in group.values()}):
            part={k:r for k,r in group.items()if key=='all' or r.get('family','open')==key}
            v=Counter(z[k]['kind']for k in part)
            groupstats[key]=dict(n=len(part),routes=v,cap=sum(not z[k]['eos']for k in part))
            if name!='mixed':
                correct=sum(z[k]['kind']=='Reference'and z[k]['eos'] and z[k]['value']==truth.parse(row['question'])['value']for k,row in part.items())
                groupstats[key].update(correct=correct)
            else:
                covered=sum(z[k]['kind']=='Focus' and all(u.casefold() in str(z[k]['value']).casefold() for u in row['verbatim'])for k,row in part.items())
                groupstats[key].update(constraints_verbatim=covered)
        checks[name]=groupstats
    return dict(details=checks,errors=Counter(q['mode']for q in errors),division=divs)
def produce():
    clear_devices()
    p=verify_pin();v4=FIT/'v4r'
    assert all(hashfile(v4/k)==h for k,h in p['independent_reader'].items())
    f=read(A/'verified.json')
    assert f['verification']
    ok=f['eligible'];l=lease()
    w,h,pg,hp=jobs.corpus();ui=jobs.interface()
    dc=read(A/'decisions.json') if U in f['tapes']else {}
    first=slices(Q,ui,w,None)
    post=slices(T,ui,w,dc)if T in f['tapes']else None
    attr={st:details(st,w,h,pg)for st in (Q,T)if st in f['tapes']}
    write(A/'attribution.json',attr)
    g=f['gates'];e=f['estimates']
    assert attr[Q]['details']['mixed']['all']['routes'].get('Focus',0)==e['base_Q']['mixed_focus']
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
    else:assert f['failed']
    n=len(list((D/'training/steps').glob('*-0.json')))
    assert n in (0,48) and n==e.get('training',{}).get('steps',0)
    assert not any(z.suffix in {'.safetensors','.pt','.bin'}for z in (D/'training').rglob('*'))
    assert not (v4/'run/training/formal/done-0.json').exists()or (D/'summary.json').exists()
    route='FIT_AFTER_CONFIRMED_HANDOFF' if ok else 'STOP_D4'
    files=[D/'protocol.json',D/'freeze.json',D/'PERMANENT_EXCLUSIONS.json',D/'lease-final.json',D/'resource-ledger.json',D/'devices/granted.json',D/'logs/commands.jsonl',D/'logs/events.jsonl',A/'verified.json',A/'preflight.json',A/'legacy.json',A/'continuity.json',A/'handoff-tests.json',A/'attribution.json']
    for pattern in ('seals/*.json','training/*.json','training/steps/*.json','signals/*.json','devices/after.jsonl','devices/*-exit.json','devices/segment-*.json','devices/confirmed-owner.json','devices/confirm-extra.jsonl','analysis/raw-*.json','analysis/detail-*.json','analysis/errors-*.json','analysis/decisions.json'):
        files+=list(D.glob(pattern))
    files+=[A/file for file in ('finalize.py','continuity.py','check_delivery.py','window.py','run-window.sh','check_package.py','check_handoff.py')]
    evidence={rel(file):hashfile(file)for file in files}
    write(A/'index.json',evidence)
    stop=read(D/'signals/stop.json')if(D/'signals/stop.json').exists()else None
    if stop:
        assert stop['route']==route and not ok
        reasons=[q.replace('mixed_intrusion_','').replace('pair<=','pair_leak<=').replace('postb<=','postb_leak<=')for q in stop['failed']]
        assert all(any(y.endswith('.'+k)for y in f['failed'])for k in reasons)
    else:assert U in f['tapes']
    result=dict(study='BlindCheck-Cal v4r | D4',verified=True,protocol=pin(),spec=p['spec'],q=read(D/'checks/first.json')['prompt_hashes']['Q'],
         full_handoff_check=True,resource=l,discarded=bool(n),disposable_steps=n,formal_at_decision=0,external_api_calls=0,prior_diagnostic_exclusions=p['inputs']['PERMANENT_EXCLUSIONS.json'],
         counts=f['tapes'],estimates=e,pre_slices=first,post_slices=post,gates=g,failed=f['failed'],route=route,diagnostics=attr,
         directions=sum(a['directions']for a in f['tapes'].values()),tokens=sum(a['tokens']for a in f['tapes'].values()),
         independent_sha=evidence['analysis/verified.json'],evidence_index=hashfile(A/'index.json'),decided_utc=f['verified_utc'],
         fit_protocol=hashfile(v4/'protocol.json'),disposable_state='discarded_on_process_exit' if n else 'never_created',
         formal_fits_at_gate=0,evaluated_panels_at_gate=0,stop_utc=stop['utc'] if stop else None,
         unmeasured=[st for st in STAGES if st not in f['tapes']])
    write(D/'summary.json',result)
    write(D.parent/'D4_SUMMARY.json',result)
    save(D/'progress.json',dict(status=route,clock=local(),disposable=n,formal=0,returned=True,summary=hashfile(D/'summary.json'),gpu_hours=l['gpu_hours'],api=0))
    print(compact(dict(route=route,failures=f['failed'],base=first['all'],post=post and post['all'],seconds=round(l['seconds'],3),steps=n)))
if __name__=='__main__':produce()
