"""CPU-only gate tests for owner approval and loss of a complete boundary. No actual socket or GPU calls."""
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import guard
from base import *
def test():
    clear_devices();verify_pin()
    uid=os.getuid()
    assignment=dict(kind='socket',address='tsr-simulated-cpu-only',peer=77773)
    idle=[dict(uuid=u,used=4*2**20,pids=[])for u in UIDS]
    occupied=[{**r,'pids':[4444],'used':25*2**30}for r in idle]
    class Worker:
        def poll(self):return None
    class Peer:
        def __init__(self,peer,response):self.peer=peer;self.response=response
        def connect(self,a):assert a=='\0'+assignment['address']
        def getpeername(self):return self.peer
        def getsockopt(self,*a):return guard.struct.pack('3i',self.peer,uid,uid)
        def sendall(self,s):assert s==b'READY\n'
        def recv(self,n,*a):return self.response
        def settimeout(self,t):assert t>0
    cases=[]
    for label,peer,response,reads in [('accepted',77773,b'GO\n',[idle,idle]),('wrong_owner',77774,b'GO\n',[]),
            ('no_grant',77773,b'NO\n',[]),('collision',77773,b'GO\n',[idle,occupied])]:
        called=[]
        stub=Peer(peer,response)
        def pop():return reads.pop(0)
        def send(procs,s):assert s==b'G';called.append(s);return [0,0]
        ok=False
        with patch.object(guard.socket,'socket',return_value=stub),patch.object(guard,'command',return_value=['fake_plasticity_peer']):
            try:
                record,link=guard.trigger(assignment,[Worker(),Worker()],pop,send,None)
                assert record['before']==[idle,idle] and link is stub
                ok=True
            except (AssertionError,RuntimeError):pass
        assert (label=='accepted')==ok==(len(called)==1)
        cases.append(label)
    with patch.object(guard,'command',return_value=['plasticity/watchdog_hold_0_1.py']),patch.object(guard,'ancestry',return_value=[4444,5555]):
        assert guard.bound_owner(occupied,dict(binding=assignment))[0]
        assert not guard.bound_owner(idle,dict(binding=assignment))[0]
    rc=dict(code=0,ids=[0,1],uuid=UIDS)
    assert guard.check_receipt(rc,{'attempts':[rc]})
    assert not guard.check_receipt(rc,{})
    for mod in [dict(code=1),dict(foreign=[[1,1234]]),dict(ids=[1]),dict(uuid=UIDS[::-1])]:
        bad={**rc,**mod}
        assert not guard.check_receipt(bad,{'attempts':[bad]})
    for name,n in guard.WAVES.items():
        try:guard.job_after(name,'eval',n-1)
        except ValueError:pass
        else:raise AssertionError('cross-wave')
    ans=dict(cpu_only=True,socket_simulation=cases,actual_sockets=0,bound_ownership_controls=2,receipt_controls=6,skipped_wave_transitions=2,driver=hashfile(HERE/'guard.py'))
    write(D/'analysis/handoff-tests.json',ans)
    print(compact(ans))
if __name__=='__main__':test()
