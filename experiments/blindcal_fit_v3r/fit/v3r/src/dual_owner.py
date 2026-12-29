"""Only full 0/1 upstream pairs under the appropriate live exclusive owner may yield a segment."""
from scope3 import *
import guard
import re
# This inode was read from /proc/1603632/fdinfo/5; high-level owner may change. Never open any lock.
LOCK=WP.parent/'agentic_mfl_parallel/dedicated_0_1/supervisor.lock'
def lock_record(pid):
    path=Path('/proc')/str(pid)
    try:
        for fd in (path/'fd').iterdir():
            try:
                if os.readlink(fd)!=str(LOCK):continue
                bits=(path/'fdinfo'/fd.name).read_text().splitlines()
                if not any('WRITE' in l and str(pid)in l.split() and l.startswith('lock:') for l in bits):continue
                return dict(pid=pid,lock=str(LOCK),fd=fd.name,proof=[l for l in bits if l.startswith(('lock:','ino:'))],
                        start=int((path/'stat').read_text().rsplit(')',1)[1].split()[19]),argv_sha=idh(command(pid)))
            except OSError:continue
    except OSError:pass
    return None
def supported(pid,wave):
    cmd=command(pid)
    if wave==3:return pid==MASTER and str(WP/'master_queue_0_1.py') in cmd
    if wave!=4 or pid==MASTER:return False
    return any(x.endswith('/extend_queue.py')and str(WP)in x for x in cmd)and '--promote'in cmd
def locate_owner():
    if supported(MASTER,3):
        return 3,MASTER
    for line in Path('/proc/locks').read_text().splitlines():
        s=line.split()
        if len(s)>=6 and s[3]=='WRITE'and s[4].isdigit() and supported(int(s[4]),4):
            z=int(s[4])
            if lock_record(z):return 4,z
    return 0,0
def live():
    wave,pid=locate_owner()
    if not wave:return None
    proof=lock_record(pid)
    if not proof:return None
    root=WP/ROOTS[wave]
    for w in children(pid):
        if str(root/'wave.py')not in command(w):continue
        for p in children(w):
            av=command(p)
            if len(av)<3 or av[-3]!=str(root/'source/pair.py')or not av[-1].isdigit():continue
            job=wave,av[-2],int(av[-1])
            if job not in JOBS:continue
            return dict(master=pid,wave=w,pair=p,job=list(job),observed=time.time(),pair_argv_sha=idh(av),
                      wave_argv_sha=idh(command(w)),owner_proof=proof)
    return None
def ownership(t):
    return supported(t['master'],t['job'][0]) and lock_record(t['master'])==t['owner_proof']
def strict_trigger(gone,last,devices,admit,bind):
    w=bind['job'][0]
    if w==3:return guard.trigger(gone,last,devices,admit,bind)
    return (w==4 and bind['job']in [list(x)for x in JOBS if x[0]==4 and next_pair(x)]
        and bind['master']!=MASTER and bind['owner_proof']['pid']==bind['master']
        and bind['pair']in gone and all(v is True for v in gone.values()) and ok_line(last)
        and last['job']==bind['job']and admit.get('readable')is True and admit.get('selected')is False
        and len(devices)==2 and vacant(devices))
def chain_observer(chains,job,owner):
    t=guard.observe_owner(chains,job)
    if job[0]!=4:return t
    if all(len(c)==1 and owner in c[0] for c in chains.values()) and supported(owner,4)and lock_record(owner):
        t.update(master=owner,matched=bool(t['pair']),lock=lock_record(owner))
    return t
