"""One-shot reconstruction of a two-card handback, using only archived evidence."""
from pathlib import Path
import sys,datetime as dt
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
import return_chain
from dual_owner import strict_trigger as trigger
def lines(p):return [json.loads(z)for z in p.read_bytes().splitlines()]
def ts(s):return dt.datetime.fromisoformat(s).timestamp()
def cst(t):return dt.datetime.fromtimestamp(t,dt.timezone(dt.timedelta(hours=8))).isoformat(timespec='milliseconds')
def audit():
    clear_devices();return_chain.verify()
    p=D/'devices';grant=read(p/'granted.json');ret=read(p/'return.json');obs=read(p/'post.json')
    tag=ret['lease'];lanes={};events=lines(D/'logs/events.jsonl');launch=read(D/'launched.json')
    armed=next(e for e in events if e['event']=='armed'and e['lease']==tag)
    assert set([grant['binding']['pair']])<=set(grant['pids'])==set(map(int,grant['pid_absent']))
    for fields in [('pid_absent','usage','gpu','wave'),('second_absent','second_usage','second','second_wave')]:
        a,b,c,d=[grant[k]for k in fields]
        assert trigger({int(k):v for k,v in a.items()},b,c,d,grant['binding'])
    assert armed['pids']==ret['pids'] and ret['exits']==[0,0]and ret['uuids']==UIDS
    start=grant['wall'];end=ret['both_exited'];spent=end-start
    for i,u in enumerate(UIDS):
        worker=[v for v in lines(D/'records'/('worker-'+str(i)+'.jsonl'))if v['lease']==tag]
        assert [v['event'] for v in worker[:3]]==['ready','reserve','loaded']and worker[-1]['event']=='return'
        assert {v['pid']for v in worker}=={ret['pids'][i]}and all(t['uid']==u for t in worker)
        ready,res,loaded=worker[:3]
        assert not ready['cuda_initialized'] and res['allocated_bytes']>=28*2**30
        lanes[u]=dict(pid=ret['pids'][i],dispatch_s=grant['activation'][i]-start,entry_s=res['start']-start,allocated_s=res['allocated']-start,
            reserve_GiB=res['allocated_bytes']/2**30,under_one_s=res['allocated']-start<1,model_load_s=loaded['seconds'],
            reserve_cst=cst(res['allocated']),loaded_cst=cst(ts(loaded['utc'])),returned_cst=cst(ts(worker[-1]['utc'])),
            generated={x['event']:x['persisted']for x in worker[3:-1]if 'persisted'in x})
    ms=lines(p/'monitor.jsonl')
    active=[m for m in ms if m['active']not in ('reserve','return')]
    all_owned=bool(active)and all(all(z['pids']==[ret['pids'][j]]for j,z in enumerate(m['gpu']))for m in active)
    assert all_owned and not any(e['event']=='yield_foreign'for e in events)
    watched=lines(p/'post.jsonl')
    own_clear=all(not any(pid in chain for chain in z['pids'][u]for pid in ret['pids']) for z in watched if 'pids'in z for u in UIDS)
    restored=obs['active'];assert restored['matched']and own_clear
    assert restored['ancestry']['master']==grant['binding']['master'] or restored['ancestry']['wave']
    assert restored['wave2']['selected']and all(z[0]>=512 and z[1]>0 for z in restored['used'].values())
    assert min(ret['ram_gib'],restored['ram'])>=220 and spent<=2100
    assert spent==ret['elapsed']
    stages={}
    for a in events:
        if 'stage' in a:
            stages.setdefault(a['stage'],{})[a['event']]=ts(a['utc'])
    reserved=all(t['under_one_s']for t in lanes.values())
    out=dict(segment=LEASE_NO,protocol=launch['protocol'],worker=lanes,upstream=grant['binding'],armed=cst(ts(armed['utc'])),trigger=cst(start),
        n_tracked=len(grant['pids']),wait_s=grant['wait_s'],ram_at_exit=ret['ram_gib'],entry_under_1s=all(t['entry_s']<1 for t in lanes.values()),
        allocation_under_1s=reserved,returned=cst(end),stages=stages,no_foreign=all_owned,no_own_pids_after=own_clear,exits=ret['exits'],
        release_skew_us=(max(ret['requested'])-min(ret['requested']))*1e6,wall_s=spent,allocated_gpu_h=spent/1800,
        downstream=restored['ancestry'],first_selection_cst=cst(obs['selection']['wall']),seconds_to_selection=obs['selection']['since_return'],
        resumed=cst(restored['wall']),after_s=restored['since_return'],memory_after=restored['ram'],evidence_foreign_free=len(active),
        full_handoff_check=True,timing_exception=not reserved,outcome=ret['outcome'],snapshot_hashes={q.name:hashfile(q) for q in p.iterdir()if q.suffix in ('.json','.jsonl')})
    write(D/'lease-final.json',out);print(compact({k:v for k,v in out.items()if k not in ['snapshot_hashes','stages','upstream','worker']}))
    return out
if __name__=='__main__':audit()
