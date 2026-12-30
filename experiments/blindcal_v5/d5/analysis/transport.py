"""Read-only transfer addendum. Never see CUDA until GO and never return after just one vacant read."""
from pathlib import Path
import sys,os,datetime
A=Path(__file__).resolve().parent
sys.path.insert(0,str(A.parent/'src'))
import lease,guard
from base import *
DONOR=PL/'post/tsr_v5_20261230'
AMEND=SPEC.parent/'FIT_V5_SOCKET_APPROVAL.md'
SIGN='ad6e536c6bd37d1f3e5f5614e2bc67d42ce659f05dab8a0ec742a86a4fa8d589'
SERVER='999e9c43ae6d624262c1c06bd1b4f074ac7be9daa4f3d53dfb78da79b1c35896'
ORIGINAL=lease.return_read
def double_vacant(get,root,grant,sock,released,pids):
    def two():
        x=get()
        if not guard.vacant(x):return x
        once=time.time()
        y=get()
        t=dict(first=once,second=time.time(),x=x,y=y,vacant=guard.vacant(y))
        logline(root/'devices/double-release.jsonl',t)
        return y
    return ORIGINAL(two,root,grant,sock,released,pids)
def ticket(number,mode):
    clear_devices(); verify_pin()
    assert hashfile(AMEND)==SIGN and hashfile(DONOR/'bridge.py')==SERVER
    doc=read(DONOR/'ready.json')
    assert doc['bridge_sha256']==SERVER and doc['per_lease_limit_s']==2100 and doc['physical']==[0,1]and doc['max_leases']==6
    assert doc['bridge_pid']==1605609 and doc['bridge_birth']==675779559 and doc['master_birth']==675661062
    assert doc['wave8_master_pid']==1496511 and doc['watchdog_pid']==2138612
    p=AMEND.read_text()
    assert doc['address']in p and pin()in p and hashfile(FIT/'v5/protocol.json') in p
    assert doc['new_grants_before']=='2026-12-31T00:00:00+08:00'
    assert 1<=number<=6 and (mode=='d5')==(number==1)
    assert mode in ('d5','cache','train','measure')
    if number>1:
        r=read(D/'summary.json')
        assert r['route']=='FIT_AFTER_CONFIRMED_HANDOFF' and r['verified'] and r['full_handoff_check'] and r['discarded']
    owners={}
    for pid,b in [(1605609,675779559),(1496511,675661062),(2138612,614007989)]:
        if not Path('/proc',str(pid)).is_dir():
            assert pid!=1605609 and number>1
            continue
        assert guard.pidstart(pid)==b and guard.plasticity(pid)
        owners[str(pid)]=b
    start=datetime.datetime.fromisoformat(doc['armed_cst']).timestamp()
    end=datetime.datetime.fromisoformat(doc['new_grants_before']).timestamp()
    assert start<=time.time()<end
    events=[json.loads(t)for t in (DONOR/'bridge.jsonl').read_bytes().splitlines()if t]
    assert len([x for x in events if x['event']=='granted'])==len([x for x in events if x['event']=='returned'])==number-1
    obj=dict(kind='socket',address=doc['address'],peer=doc['bridge_pid'],birth=doc['bridge_birth'],source=str(AMEND),
        approval=SIGN,owners=owners,mode=mode,segment=number,d5=pin(),v5=hashfile(FIT/'v5/protocol.json'),
        start=start,end=end,reconnect=True,transport=hashfile(Path(__file__)),service_hash=SERVER,ready_file=hashfile(DONOR/'ready.json'))
    path=D/'grants'/f'{number:02d}-{mode}-{obj["peer"]}.json'
    write(path,obj);guard.authority(path,mode,number);return path
def main():
    clear_devices()
    if len(sys.argv)==4 and sys.argv[1]=='ticket':
        print(ticket(int(sys.argv[2]),sys.argv[3]));return
    mode,seg,path=sys.argv[1:]
    assert ticket(int(seg),mode)==Path(path).resolve()
    lease.return_read=double_vacant
    lease.execute(mode,path,int(seg))
if __name__=='__main__':main()
