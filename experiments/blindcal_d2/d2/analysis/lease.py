"""Validate the single transfer from local receipts. No GPU or donor access required."""
from pathlib import Path
import sys,datetime as dt
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
from guard import trigger
def ts(s):return dt.datetime.fromisoformat(s).timestamp()
def cst(t):return dt.datetime.fromtimestamp(t,dt.timezone(dt.timedelta(hours=8))).isoformat(timespec='milliseconds')
def lines(p):return [json.loads(z)for z in p.read_text().splitlines()]
def audit():
    clear_devices();h=verify_pin()
    p=D/'devices'
    grant=read(p/'granted.json');ret=read(p/'return.json');obs=read(p/'post.json')
    tag=ret['lease'];lanes={}
    events=lines(D/'logs/events.jsonl')
    armed=next(e for e in events if e['event']=='armed'and e['lease']==tag)
    ensure({grant['binding']['pair']}<=set(grant['pids'])==set(map(int,grant['pid_absent'])))
    ensure(trigger({int(k):v for k,v in grant['pid_absent'].items()},grant['usage'],grant['gpu'],grant['wave'],grant['binding']))
    ensure(trigger({int(k):v for k,v in grant['second_absent'].items()},grant['second_usage'],grant['second'],grant['second_wave'],grant['binding']))
    ensure(armed['pids']==ret['pids'] and ret['exits']==[0,0] and ret['uuids']==UIDS)
    for i,u in enumerate(UIDS):
        worker=[v for v in lines(D/'records'/('worker-'+str(i)+'.jsonl'))if v['lease']==tag]
        ensure([v['event']for v in worker]==['ready','reserve','loaded',Q,C,B,'update',T,V,U,'return'])
        ensure({v['pid']for v in worker}=={ret['pids'][i]}and all(t['uid']==u for t in worker))
        ready,res,loaded,q,c,b,m,t,v,o,done=worker
        ensure(not ready['cuda_initialized'] and res['allocated_bytes']>=28*2**30)
        dispatched=grant['activation'][i]-grant['wall']
        lanes[u]=dict(pid=ret['pids'][i],dispatch=dispatched,entry=res['start']-grant['wall'],allocated=res['allocated']-grant['wall'],
              reserve_GiB=res['allocated_bytes']/2**30,under_one_second=(res['allocated']-grant['wall']<1),model_load=loaded['seconds'],
              arm_cst=cst(ts(ready['utc'])),reserve_cst=cst(res['allocated']),loaded_cst=cst(ts(loaded['utc'])),
              levels={x['event']:x['allocated']/2**30 for x in (loaded,q,c,b,m,t,v,o,done)},
              groups={x['event']:x['persisted']for x in (q,c,b,t,v,o)},end_cst=cst(ts(done['utc'])))
    meters=lines(p/'monitor.jsonl')
    active=[m for m in meters if m['active']not in ('reserve','return')]
    all_owned=all(all(row['pids']==[ret['pids'][j]] for j,row in enumerate(m['gpu']))for m in active)
    mark=ret['both_exited'];up=h['handoff']['upstream_parent']
    watched=lines(p/'post.jsonl')
    valid=[q for q in watched if q.get('wave2',{}).get('selected') and q.get('matched')and all(any((q['ancestry']['wave'] in chain or up in chain) and q['ancestry']['pair']in chain for chain in q['pids'][u])for u in UIDS)]
    restored=next((t for t in valid if min(z[0]for z in t['used'].values())>=512),None)
    returned=bool(restored and obs['confirmed']==restored)
    start=grant['wall'];spent=mark-start
    stages={}
    for st in STAGES:
        times={a['event']:ts(a['utc'])for a in events if a.get('stage')==st and a['event'] in ['start_stage','end_shards','barrier_ok']}
        seal=read(D/'seals'/(st+'.json'))
        duration=times['end_shards']-times['start_stage']
        receipts=[read(D/'raw'/st/gid/'receipt.json')for gid in seal['receipts']]
        stages[st]=dict(n=seal['requests'],tokens=seal['tokens'],caps=seal['caps'],seconds=duration,
            start=cst(times['start_stage']),finish=cst(times['end_shards']),sealed=cst(times['barrier_ok']),
            barrier_s=times['barrier_ok']-times['end_shards'],tokens_per_s_2gpu=seal['tokens']/duration,
            n_batches=len(receipts),peak_allocated_GiB=max(v['max_allocated']for v in receipts)/2**30,
            peak_reserved_GiB=max(v['max_reserved']for v in receipts)/2**30)
        ensure(sum(x['groups'][st]for x in lanes.values())==count(st)==seal['requests'])
    times={a['event']:ts(a['utc'])for a in events if a.get('stage')=='update'}
    stages['update']=dict(n=48,start=cst(times['start_stage']),finish=cst(times['end_shards']),
        seconds=times['end_shards']-times['start_stage'],sealed=cst(times['barrier_ok']),barrier_s=times['barrier_ok']-times['end_shards'])
    on_time=all(0<=v['entry']<1 and 0<=v['dispatch']<1 for v in lanes.values())
    assert not any(v['event']=='yield_foreign'for v in events)
    summary=dict(protocol=pin(),lease=tag,entered_under_1s=on_time,armed=cst(ts(armed['utc'])),trigger=cst(start),returned=cst(mark),
        usage_digest=grant['usage'],all_tracked_absent=all(grant['pid_absent'].values()),tracked=grant['pids'],both_free=grant['second'],wait_seconds=grant['wait_s'],
        n_polls=grant['poll_count'],poll_seconds=armed['poll_seconds'],worker=lanes,
        stages=stages,lease_seconds=spent,allocated_gpu_hours=2*spent/3600,release_dispatch_skew_s=max(ret['requested'])-min(ret['requested']),
        observation_samples_during_load_and_work=len(active),exclusive_observed=all_owned,no_own_pids_after=all(not any(ret['pids'][j]in chain for chain in z['pids'][u]) for z in watched if 'pids'in z for j,u in enumerate(UIDS)),
        exits=ret['exits'],ram_at_exit_GiB=ret['ram_gib'],first_available=obs['mem_available_ge_220'],upstream_parent=up,
        post_seconds=obs['duration'],both_vacant_observed=bool(obs['vacant_pair']),
        job=grant['binding'],own_exit_clock_skew_s=abs(ts(lines(D/'records/worker-0.jsonl')[-1]['utc'])-ts(lines(D/'records/worker-1.jsonl')[-1]['utc'])),
        full_handoff_check=bool(returned and obs['mem_available_ge_220'] and all_owned and spent<=2100 and on_time),
        resumed=returned,resumed_cst=cst(restored['wall'])if restored else None,elapsed_to_resumed=restored['since_return']if restored else None,
        gpu_MiB_at_resume=restored['used']if restored else None,
        gpu_MiB_peaks_visible_for_owner={u:max((z['used'][u][0]for z in valid),default=None)for u in UIDS},
        grant_sha=hashfile(p/'granted.json'),return_sha=hashfile(p/'return.json'),telemetry=hashfile(p/'post.jsonl'),own_telemetry=hashfile(p/'monitor.jsonl'),
        post_activation=obs.get('active'),selection=obs.get('selection'),
        disposable_models=1,formal_models_fitted=0,api_calls=0,pause_events=[e for e in events if e['event']=='telemetry_paused'])
    write(D/'lease-final.json',summary)
    print(compact({k:summary[k]for k in ['armed','trigger','returned','allocated_gpu_hours','ram_at_exit_GiB','resumed','resumed_cst']}))
if __name__=='__main__':audit()
