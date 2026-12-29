"""Offline tests. No IPC, model, queue or GPU. All times, credentials, and devices are fixtures."""
from pathlib import Path
import json,os,sys,types
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bridge_lease as h
import measurement_socket as m
tests=[]
def ok(v,key):
    assert v,key
    tests.append(key)
def reject(key,f,*a):
    try:f(*a)
    except (AssertionError,RuntimeError):tests.append(key);return
    raise AssertionError(key)
def snap(n=0,p=(0,0)):
    return [dict(uuid=h.g.UIDS[j],pids=[p[j]]if p[j]else [],used=n<<20)for j in (0,1)]
class Proc:
    def poll(self):return None
ps=[Proc(),Proc()]
class Clock:
    def __init__(self):self.t=h.START+45
    def time(self):return self.t
    monotonic=time
    def sleep(self,d):self.t+=d
clock=Clock()
class Fake:
    def __init__(self,rc=b'GO\n'):self.sent=[];self.rc=rc;self.closed=None
    def connect(self,host):assert host=='\0offline'
    def settimeout(self,d):self.timeout=d
    def sendall(self,msg):self.sent.append(msg)
    def recv(self,n,flags):assert n==3;return self.rc
    def close(self):assert self.closed is None;self.closed=clock.t
def exercise(**kw):
    mock=Fake(kw.get('rc',b'GO\n'))
    reads=iter(kw.get('reads',[snap(),snap()]))
    hits=[]
    wait=[0]
    def select(*args):
        if wait[0]<23:
            wait[0]+=1;clock.sleep(45)
            return [],[],[]
        return [mock],[],[]
    def send(procs,op):
        assert op==b'G' and procs==ps;hits.append(op)
        return [clock.t]*2
    with patch.object(h,'credentials',return_value={}),patch.object(h,'peer_id',return_value=kw.get('peer',(h.PEER,os.getuid()))),patch.object(h,'edge',return_value='after_wave5'),patch.object(h.socket,'socket',return_value=mock),patch.object(h.select,'select',side_effect=select),patch.object(h.g,'linked',return_value=kw.get('linked',True)):
        clock.t=h.START+45
        try:
            z,live=h.trigger(dict(kind='socket',peer=h.PEER,address='offline'),ps,lambda:next(reads),send,h.R/'segments/06/devices')
        except (RuntimeError,AssertionError):
            assert not hits and mock.closed
            raise
        assert mock is live and mock.closed is None and hits==[b'G']
        return z,live
def which(pid):
    if pid==h.MASTER:return str(h.g.FOLLOWUP)
    if pid==777:return str(h.g.FOLLOWUP/'wave7_rl_baselines')
    return '/'
def cmd(pid):
    return {h.MASTER:['python','master.py'],h.WATCH:['/plasticity/watchdog_hold_0_1.py']}.get(pid,[])
def ancestry(pid):return {888:[888,777,h.MASTER],666:[666,h.MASTER],999:[999,h.WATCH]}.get(pid,[pid])
def tests_main():
    assert not os.environ.get('CUDA_VISIBLE_DEVICES')
    reject('early',h.route,h.START-.1);reject('late',h.route,h.END)
    ok(h.route(h.START)==5700,'full_wait')
    with patch.object(h,'time',clock),patch.object(h.g,'pidstart',side_effect=h.BORN.__getitem__),patch.object(h.g,'logline'),patch.object(h.g,'ram',return_value=246.),patch.object(h.g,'ancestry',side_effect=ancestry),patch.object(h.g,'command',side_effect=cmd),patch.object(h,'cwd',side_effect=which):
        reject('wrong_peer',lambda:exercise(peer=(1,os.getuid())))
        reject('wrong_uid',lambda:exercise(peer=(h.PEER,os.getuid()+1)))
        reject('non_go',lambda:exercise(rc=b'NO\n'))
        reject('eof',lambda:exercise(rc=b''))
        reject('lost',lambda:exercise(linked=False))
        reject('foreign',lambda:exercise(reads=[snap(),snap(50,(888,0))]))
        z,s=exercise(reads=[snap(100),snap(100),snap(99),snap(99)])
        ok(z['wall']-z['ready']==1035 and s.sent==[b'READY\n'],'wait_1035s_once')
        ok(z['before']==[snap(99),snap(99)],'both_below_100_no_process')
        for p,target in [((888,888),h.MASTER),((999,999),h.WATCH),((666,666),None),((888,666),None),((888,999),None),((0,888),None),((111,222),None)]:
            ok(h.owners(snap(8192,p))[0]==target,'ownership_'+str(p))
        with patch.object(h.g,'pidstart',return_value=0):
            ok(h.owners(snap(124,(888,888)))[0]is None,'pid_reuse')
        clock.sleep(1733)
        rows=[snap(100),snap(12,(12,0)),snap(23,(113,0)),snap(1),snap(8192,(888,888))]
        def read():
            if len(rows)>1:
                assert s.closed is None
                return rows.pop(0)
            assert s.closed is not None
            return rows[0]
        res=h.return_read(read,h.R,z,s,clock.time(),[12,13])
        ok(res['confirmed']and res['last']['return_owner']==h.MASTER and res['closed']==s.closed==res['free_read']<res['upstream_at'],'close_after_empty_before_upstream')
    with patch.object(m,'units',return_value={'state':'train','all_legs':[1]*4}):
        reject('no_fourth_leg_evaluation',m.ready)
    with patch.object(m,'units',return_value={'state':'measure','all_legs':[1]*5}),patch.object(m,'load',return_value={'source_arms':['intermediate']}):
        reject('endpoint_exclusion',m.ready)
    print(json.dumps(dict(cpu=True,network=False,fixture_count=len(tests),passed=tests,
        files={p.name:h.sha(p)for p in [Path(__file__),Path(m.__file__),Path(h.__file__)]},
        approval=h.GRANT_SHA),indent=2,sort_keys=True))
if __name__=='__main__':tests_main()
