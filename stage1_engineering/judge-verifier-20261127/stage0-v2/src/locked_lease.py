"""Cooperate with the node's per-UUID advisory locks without creating or modifying them."""
import fcntl,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT,dump,progress
import run
def idle(s):
    clients={u for u,p in s['processes']}
    return [u for u,name,m,v in s['gpus'] if 'A800' in name and u not in clients and int(m)<=4 and int(v)==0]
def main():
    lockdir=Path.home()/'.local/state/cedar-repo-watch/gpu-locks'
    original=run.snapshot
    start=time.monotonic()
    progress('waiting_for_free_A800_and_unheld_host_UUID_lock')
    history=OUT/'logs/lock-polls.jsonl'
    while time.monotonic()-start<300:
        ss=original();available=idle(ss)
        with history.open('a') as log:log.write(json.dumps(dict(time=time.time(),physically_idle=available))+'\n')
        for uuid in available:
            with (lockdir/uuid).open('rb') as lock:
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:continue
                if uuid not in idle(original()):continue
                dump(OUT/'logs/host-lock.json',dict(uuid=uuid,lock_file_opened_read_only=str(lockdir/uuid),time=time.time(),
                    acquired_nonblocking_after_idle_and_rechecked=True,start_snapshot=ss))
                def restricted():
                    snap=original()
                    return dict(gpus=[r for r in snap['gpus'] if r[0]==uuid],processes=snap['processes'])
                run.snapshot=restricted
                try:
                    run.lease('step')
                    for _ in range(30):
                        if uuid in idle(original()):break
                        time.sleep(1)
                    run.lease('restore')
                finally:
                    dump(OUT/'logs/host-lock-release.json',dict(uuid=uuid,time=time.time()))
                return
        time.sleep(2)
    dump(OUT/'logs/no-idle-GPU.json',dict(reason='no physically idle and lock-free GPU during 300s',last=original()))
    raise RuntimeError('No safely reservable local A800')
if __name__=='__main__':main()
