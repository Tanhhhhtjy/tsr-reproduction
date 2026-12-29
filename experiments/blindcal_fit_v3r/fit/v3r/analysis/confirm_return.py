"""Read-only follow-up to the initial 30 s observation. Uses only /proc + device status. No lease or CUDA."""
from pathlib import Path
import sys,os,time,datetime,subprocess,json,hashlib
here=Path(__file__).resolve().parent
d=here.parent/'run/segments/06/devices'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def process(pid):
    t=(Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[-1].split()
    return dict(pid=pid,ppid=int(t[1]),start_tick=int(t[19]))
def chain(pid):
    z=[]
    while pid>1 and len(z)<15:
        a=process(pid);z.append(a)
        pid=a['ppid']
    return z
def audit():
    assert __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
    ret=read(d/'return.json')
    l=read(d.parent/'lease-final.json')
    assert sha(d/'return.json')==l['devices']['return.json']
    assert sha(d/'post-release.json')==l['devices']['post-release.json']
    assert l['returned_before_disconnect'] and ret['outcome']=='MEASURE_COMPLETE'
    approval=here.parent/'recovery/approved-window.json'
    assert l['approval_sha']==sha(approval)
    w=read(approval)['watchdog_pid']
    assert not l['watchdog_lineage_verified'] and w==2138612
    prior=read(d/'post-release.json')
    assert all(not u['pids'] for t in prior for u in t['devices'])
    out=[]
    tick=os.sysconf('SC_CLK_TCK')
    for i in range(2):
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat()
        stamp=time.time()
        raw=subprocess.check_output(['nvidia-smi','-i','0,1','--query-compute-apps=gpu_uuid,pid,used_memory','--format=csv,noheader,nounits'],text=True,timeout=15)
        rows=[]
        for a in raw.strip().splitlines():
            u,p,m=map(str.strip,a.split(','))
            ancestry=chain(int(p))
            rows.append(dict(uuid=u,pid=int(p),MiB=int(m),ancestors=ancestry,watchdog_lineage=any(v['pid']==w for v in ancestry)))
        elapsed=time.time()-ret['socket_closed']
        assert len(rows)==2 and {a['uuid']for a in rows}==set(ret['uuids'])
        assert all(a['watchdog_lineage']and a['pid'] not in ret['pids'] and a['MiB']>=24*1024 for a in rows)
        out.append(dict(utc=utc,time=stamp,by_seconds=elapsed,processes=rows))
        if i==0:time.sleep(1.1)
    assert [a['pid']for a in out[0]['processes']]==[a['pid']for a in out[1]['processes']]
    receipt=dict(status='DOWNSTREAM_WATCHDOG_CONFIRMED_LATER',watchdog_pid=w,original_30s_observed=False,
                 release_receipt=sha(d/'return.json'),primary_observation=sha(d/'post-release.json'),lease_digest=sha(d.parent/'lease-final.json'),
                 last_empty_s=prior[-1]['time']-ret['socket_closed'],by_seconds=out[0]['by_seconds'],samples=out,clktck=tick,
                 method='Two read-only nvidia-smi /proc samples. Time bound is first documented follow-up here, not claimed start of reservation.')
    dest=d/'post-supplement.json'
    with dest.open('x')as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write('\n')
    print(receipt['status'],receipt['last_empty_s'],receipt['by_seconds'],out[0]['processes'][0])
if __name__=='__main__':audit()
