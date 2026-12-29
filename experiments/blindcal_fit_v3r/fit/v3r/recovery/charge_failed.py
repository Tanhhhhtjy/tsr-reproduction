"""Charge the partial fifth allocation without fabricating a successful segment or release handshake."""
import datetime as dt
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from scope3 import *
R=V3/'recovery'
def iso(t):
    return dt.datetime.fromtimestamp(t,dt.timezone(dt.timedelta(hours=8))).isoformat(timespec='milliseconds')
def check():
    clear_devices()
    q=RUN/'segments/05/devices'
    failure=read(R/'initial-failure.json')
    f=read(q/'failure-time.json')
    assert failure['evidence']==f and failure['requests_generated']==0
    p=read(q/'post.json')
    x=p['active'];a=x['ancestry']
    assert a['matched'] and a['job']==[4,'eval',1] and x['wave2']['selected']
    assert all(len(x['pids'][k])==1 and a['pair']in x['pids'][k][0] and a['master']in x['pids'][k][0]and x['used'][k][1]>0 for k in UIDS)
    assert all(not Path('/proc',str(i)).exists() for i in f['worker_ids'])
    g=check_frozen(q/'granted.json',failure['grant_sha'])
    assert g['binding']['job']==[4,'eval',0] and all(g['second_absent'].values())and ok_line(g['usage']) and g['second_usage']==g['usage']
    assert all(vacant(g[k])for k in ('gpu','second'))and not any(g[k]['selected']for k in ('wave','second_wave'))
    assert not (q/'return.json').exists() and not (q.parent/'lease-final.json').exists()
    d=f['charged_s_upper_bound']
    assert d>0 and d<=2100 and f['ram_now_gib']>=220
    m=[json.loads(y)for y in (q/'monitor.jsonl').read_bytes().splitlines()]
    assert m and all(all(not (set(x['pids'])-{i}) for i,x in zip(f['worker_ids'],s['gpu']))for s in m)
    starts=[json.loads((q.parent/'records'/('worker-'+str(i)+'.jsonl')).read_bytes().splitlines()[1]) for i in range(2)]
    receipts=[read(V3PREV/'run/segments/01/lease-final.json')]+[read(RUN/'segments'/('%02d'%i)/'lease-final.json')for i in (2,3,4)]
    issue=dict(segment=5,status='TECHNICAL_STOP_BEFORE_FIRST_FORWARD',source=failure['lease'],
         endpoint=failure['plan']['model'],worker_pids=f['worker_ids'],uids=UIDS,
         charged_until=iso(g['wall']+d),start=iso(g['wall']),wall_upper_s=d,gpu_hours_upper=d/1800,
         charge_rule='Upper bound from observed grant through driver failure stamp after wait on both workers. No normal exit timestamps or release skew available.',
         activation_s=g['dispatch_s'],allocated_s=[v['allocated']-g['wall']for v in starts],
         downstream_job=a['job'],downstream_master=a['master'],downstream_pair=a['pair'],
         selection_observed=iso(p['selection']['wall']),active_observed=iso(x['wall']),
         observed_ram_gib=f['ram_now_gib'],own_processes_gone=True,no_foreign_in_observations=True,
         measured=0,remaining=739,all_five_bound=sum(e['allocated_gpu_h']for e in receipts)+d/1800,
         files={k:hashfile(q/k)for k in ['failure-time.json','granted.json','monitor.jsonl','post.json','post.jsonl']},
         cpu_proof={k:hashfile(R/k)for k in ['initial-failure.json','fixture.json','io-e2e.json']})
    assert all(y<1 for y in issue['allocated_s'])
    return issue
if __name__=='__main__':
    z=check()
    write(R/'segment05-cost.json',z)
    print(compact({k:v for k,v in z.items()if k not in ('files','cpu_proof')}))
