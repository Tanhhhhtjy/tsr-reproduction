"""CPU-only v4r audit. Read sealed decisions, never write in the runtime, never reopen private panel sources."""
from pathlib import Path
import sys,os,json,math,time,hashlib,datetime,collections
A=Path(__file__).resolve().parent;J=A.parent;E=J.parents[1];R=J/'run';D=E/'d4';X=R/'evaluation'
sys.path.insert(0,str(A))
from relay import check_d4,advance,PD,PF
def sha(p):
    h=hashlib.sha256()
    with p.open('rb')as f:
        for x in iter(lambda:f.read(1<<19),b''):h.update(x)
    return h.hexdigest()
def get(p):return json.loads(p.read_bytes())
def atom(p,x):
    b=(json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    if p.exists():assert b==p.read_bytes(),p
    else:
        with p.open('xb')as out:out.write(b)
def iso(t):return datetime.datetime.fromtimestamp(t,datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='milliseconds')
def units(require=False):
    q=get(D/'summary.json');check_d4(q)
    assert sha(J/'protocol.json')==PF and sha(D/'protocol.json')==PD
    first=get(D/'lease-final.json')
    assert first['full_handoff_check']and sha(D/'lease-final.json')==q['resource']['proof_sha']
    rows=[(D,first)];stage='cache'
    for root in sorted((R/'segments').glob('[0-9][0-9]')):
        if not (root/'lease-final.json').exists():
            if require:raise RuntimeError('unclosed segment')
            continue
        lease=get(root/'lease-final.json')
        assert int(root.name)==len(rows)+1 and get(root/'resource-ledger.json')==lease
        stage,_=advance(stage,len(rows)+1,lease)
        rows.append((root,lease))
    legs=[]
    for i,(root,v) in enumerate(rows,1):
        grant=get(root/'devices/granted.json');b=grant['binding']
        ids=first['uuid']
        assert ids==v['uuid']and v['start']==grant['wall']and v['seconds']==v['both_exited']-v['start']and v['segment']==i
        assert len(grant['before'])>=2 and all([a['uuid']for a in s]==ids and all(a['pids']==[]and a['used']<100*2**20 for a in s)for s in grant['before'])
        if b['kind']=='boundary':
            assert b['job']!=b['next'] and b['next']!=['train',0]and Path(b['root']).name in ['wave6_ungated','wave5_full_meta']
            assert grant['absent'] and all(grant['absent'].values())and grant['success']['passed']and grant['success']['usage']['code']==0
            assert grant['admission']['readable']and not grant['admission']['selected']
            owner=b['wave']
        else:
            assert i==6 and v['mode']=='measure' and b['kind']=='socket' and grant['owner']==b['peer']==1060896
            assert grant['edge'] in ('after_wave5','after_rawvs_iso') and grant['ready']<=grant['go']==v['start']
            assert grant['authorization']['transport']==sha(A/'bridge_lease.py')
            assert grant['authorization']['approval']=='16b5d17eca960129cc71dfd059fd0f95e0d70323be92d6ac93e390a9e09f9f45'
            owner=v['return_proof']['last']['return_owner']
            assert owner in (310790,2138612)
        assert v['exits']==[0,0]and v['full_handoff_check']and v['seconds']<=2100 and v['available']>=220
        proof=v['return_proof'];z=proof['last']
        assert proof['confirmed'] and proof['closed'] and z['donor']and z['detached']and z['gib']>=220
        assert proof['upstream_at']>=v['both_exited']and z['time']>=proof['upstream_at']
        for d in z['snapshot']:
            assert d['pids']and not set(d['pids'])&set(v['pids'])
            chains=z['chains'][d['uuid']]
            assert sorted(x[0] for x in chains)==sorted(d['pids'])
            if b['kind']=='boundary':
                assert all(owner in chain for chain in chains)
            else:
                assert all(owner in chain for chain in chains)
                assert z['owner_start']=={310790:666181980,2138612:614007989}[owner]
                assert v['both_exited']<=proof['free_read']<=proof['closed']<=proof['upstream_at']
                assert proof['closed']-grant['wall']<=2100 and proof['upstream_delay']<=300
                samples=[json.loads(x)for x in (root/'devices/after.jsonl').read_bytes().splitlines()]
                assert samples[-1]==z
                free=next(x for x in samples if x['time']==proof['free_read'])
                assert all(not x['pids'] and x['used']<100*2**20 for x in free['snapshot'])
        reserves=[get(root/'signals'/f"{v['lease']}-{k}-reserve.json")for k in (0,1)]
        assert all(r['allocated_bytes']==28*2**30 and r['pid']==v['pids'][k] and r['uid']==ids[k]for k,r in enumerate(reserves))
        assert v['start']>=(rows[i-2][1]['return_proof']['upstream_at'] if i>1 else 0.)
        times=v['return_requests']
        legs.append(dict(segment=i,job=b.get('job'),next=b.get('next'),wave=Path(b['root']).name if 'root'in b else None,
                         method=b['kind'],mode=v['mode'],lease=v['lease'],outcome=v['outcome'],sha256=sha(root/'lease-final.json'),
                         grant_sha=sha(root/'devices/granted.json'),pid=v['pids'],exit=v['exits'],seconds=v['seconds'],gpu_hours=v['card_hours'],
                         start=iso(v['start']),end=iso(v['both_exited']),assigned=iso(proof['upstream_at']),
                         handback_wait=proof['upstream_delay'],owner=owner,launch_latency=max(grant['activation'])-grant.get('exit_detect',grant['wall']),
                         reservation_latency=[x['allocated']-grant['wall']for x in reserves],release_request_us=round(1e6*(max(times)-min(times))),
                         free_gib=v['available'],handoff_gib=z['gib']))
        if b['kind']=='socket':
            legs[-1]['socket']=dict(go=iso(grant['go']),ready=iso(grant['ready']),edge=grant['edge'],peer=grant['owner'],
                idle=iso(proof['free_read']),closed=iso(proof['closed']),hold=proof['closed']-grant['wall'],approval=grant['authorization']['approval'])
    assert len({l['lease']for l in legs})==len(legs)<=6
    return dict(all_legs=legs,uuids=ids,gpu_hours=math.fsum(x['gpu_hours']for x in legs),hours_not_including_D4=math.fsum(x['gpu_hours']for x in legs[1:]),state=stage)
def rows(ledger):
    allowed={z['lease']for z in ledger['all_legs'][1:]};out={}
    for file in sorted((R/'seals').glob('*.json')):
        st=file.stem;z=get(file)
        assert sha(R/'inputs'/st/'manifest.json')==z['manifest']
        total=len(z['rows']);nt=sum(len(x['row']['ids'])for x in z['rows'].values())
        assert total==sum(z['stop'].values())
        a=collections.Counter();peak=0;reserved=0;cs=0
        for k,h in z['batches'].items():
            rec=R/'raw'/st/k/'receipt.json';assert sha(rec)==h
            x=get(rec)
            assert x['lease']in allowed and x['binding']==PD and x['protocol']==PF and x['stage']==st
            assert x['adapter']==(st in ('postq','postc','postb'))
            if x['adapter']:
                assert x['adapter_digest']==get(X/'access.json')['digest'] and x['lease']==ledger['all_legs'][5]['lease']
            assert x['uuid']==ledger['uuids'][x['rank']]
            a[x['lease']]+=x['n'];peak=max(peak,x['max_allocated']);reserved=max(reserved,x['max_reserved']);cs+=x['seconds']
        assert sum(a.values())==total
        out[st]=dict(seal=sha(file),n=total,tokens=nt,caps=z['stop'].get('CAP',0),batches=len(z['batches']),directions_by_lease=a,
                     max_allocated=peak,max_reserved=reserved,sum_batch_seconds=cs)
    return out
def gather():
    assert not os.getenv('CUDA_VISIBLE_DEVICES')
    ledger=units(True);mode=ledger['state']
    assert mode in ('stop','done') or (R/'blocked.json').is_file()
    atom(A/'resource.json',ledger)
    g=dict(d4=PD,protocol=PF,d4_result=sha(D/'summary.json'),resource=sha(A/'resource.json'),stages=rows(ledger),fit_admitted=None,fit_count=0,
           formal_steps=0,api_calls=0,panels_measured=False,monitor_measured=False,controls={})
    g['d4_reference']=get(D/'summary.json')['estimates']['e2e_both']
    for name,path in [('Q',R/'q-admission.json'),('human',R/'primary-human.json'),('supply',R/'supply-summary.json')]:
        if path.is_file():g['controls'][name]=get(path)
    ready=J/'private/reuse-map.json'
    if ready.exists():
        bank=get(J/'private/reused-extractions.json')
        reused=get(ready)
        actual=R/'inputs/extract'
        index=get(actual/'manifest.json')
        new=[item['sha'] for batch in index['batches'] for k,item in get(actual/(batch+'.json'))['items']]
        assert len(bank)==106 and not set(new)&set(bank) and set(reused.values())<=set(bank)
        assert len(new)==index['count']==len(set(new))
        g['reused_C']=dict(verified=len(bank),active=len(reused),not_requested=len(bank)-len(set(reused.values())),fresh=len(new),
                           input_map_sha=sha(ready),new_old_overlap=0)
    if mode!='done':
        assert (R/'blocked.json').exists()
        x=get(R/'blocked.json');assert not list((R/'training/formal/steps').glob('*.json'))
        g.update(route='STOP_FIT_ADMISSION',block=x['code'],fit_admitted=False)
    else:
        train=R/'training/formal';de=get(X/'decision.json');auth=get(X/'access.json');assert de['complete']
        assert auth['source_arms']==['final-384']and auth['fit_done']and auth['lease_return'] and auth['evaluation_only']
        assert auth['independent']==sha(R/'independent-training.json') and auth['adapter']==sha(train/'last/adapter_model.safetensors')
        assert auth['snapshot']==sha(train/'snapshots/384/receipt.json') and auth['protocol']==sha(J/'fit-admission.json')
        assert all(sha(X/n)==h for n,h in de['digests'].items())
        watch=get(X/'monitor.json');panels=get(X/'panels.json')
        for field in ['pool_by_group']:panels.pop(field,None)
        hist=get(R/'independent-training.json');assert hist['last']==auth['digest']
        for k in (0,1):
            st=get(train/f'ready-{k}.json'); assert st['initial_kl']==dict(q_obj_kl=0.,focus=0.,compare=0.,dialogue=0.)
            assert st['offload'] is False
        g.update(fit_count=1,formal_steps=384,panels_measured=True,monitor_measured=True,training=hist,fit_admitted=True,
                 optimizer='AdamW fused=True',initial_kl=st['initial_kl'],weights=auth['adapter'],digest=auth['digest'],
                 training_control=get(R/'admission.json')['stats'],panel_decisions=panels,instruments=get(X/'instruments.json'),
                 route=de['route'],panel_route=de['panel_only'],decision=sha(X/'decision.json'),diagnostics=de['diagnostics'],
                 independently_checked=de['independent'],monitor_check=de['monitor'],monitor={k:watch[k] for k in
                    ('stats','route','passed','pooled','exact_claim_diagnostic_only')if k in watch})
        chain=get(A/'train-chain.json')
        assert chain['endpoint']==auth['adapter'] and chain['digest']==auth['digest'] and chain['steps']==384 and chain['n_receipts']==768
        signed=ledger['all_legs'][5]
        ad=[]
        for i in (0,1):
            p=R/'segments/06/signals'/f"{signed['lease']}-{i}-adapter.json"
            z=get(p);assert z['trainable']==0 and z['adapter']==auth['digest'] and z['weights']==auth['adapter']
            assert z['lease']==signed['lease'] and z['uid']==ledger['uuids'][i]
            ad.append(sha(p))
        assert not (R/'segments/06/signals/permit.json').exists()
        g['continuity']=dict(checked=sha(A/'train-chain.json'),endpoint_receipts=ad,inference_trainable=0,prior_step=293)
        g['observation_only']={}
        for name,field in [('reference_consistency','digest'),('variant_readback','decision'),('fit_descriptives','decision')]:
            p=A/(name+'.json');assert get(p)[field]==g['decision']
            g['observation_only'][name]=sha(p)
        g['overall_passed']=de['route']=='REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'
        g['terminal']=dict(approval=signed['socket']['approval'],no_followup_authorized=True)
    output={}
    for mask in ('*.json','analysis/*.py','analysis/continuation-check.json','analysis/socket-tests.json','analysis/relay.jsonl','analysis/measurement.launch.json','analysis/wait-evaluation.sh','analysis/finish-cpu.sh',
                 'analysis/train-chain.json','analysis/lineage.json','analysis/fit_descriptives.json','analysis/variant_readback.json',
                 'analysis/reference_consistency.json','run/segments/06/devices/handshake.jsonl','run/segments/06/signals/*-adapter.json','run/*.json','run/segments/[0-9][0-9]/lease-final.json',
                 'run/segments/[0-9][0-9]/logs/commands.jsonl','run/segments/[0-9][0-9]/logs/events.jsonl','run/segments/[0-9][0-9]/signals/permit.json',
                 'run/seals/*.json','run/evaluation/*.json','run/evaluation/seals/*.json','run/training/formal/*.json',
                 'run/training/formal/last/receipt.json','run/training/formal/snapshots/*/receipt.json','run/training/formal/steps/*.json'):
        for file in J.glob(mask):
            if file.name not in ('summary.json','progress.json'):output[str(file.relative_to(J))]=sha(file)
    atom(A/'index.json',output);g['archive_index']=sha(A/'index.json')
    atom(J/'summary.json',g)
    atom(E/'FIT_V4R_SUMMARY.json',g)
    print(g['route'],g['formal_steps'],ledger['gpu_hours'],g['archive_index'])
if __name__=='__main__':
    if sys.argv[1:]==['--ledger']:print(json.dumps(units(),sort_keys=True))
    else:assert sys.argv[1:]==[];gather()
