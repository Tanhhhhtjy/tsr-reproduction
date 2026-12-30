"""Pure CPU transport fixtures: no real server, device handle or donor process query."""
import sys,os,socket,tempfile
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
import guard as g,lease
class Peer:
    def __init__(self,stream):
        self.stream=list(stream);self.sent=[];self.closed=False
    def connect(self,url):assert url=='\0tsr-v5-fixture'
    def sendall(self,b):self.sent.append(b)
    def settimeout(self,t):pass
    def recv(self,*a):
        part=self.stream.pop(0)
        if isinstance(part,Exception):raise part
        return part
    def close(self):self.closed=True
    def getsockopt(self,*a):return g.struct.pack('3i',1234,os.getuid(),0)
def must_fail(action):
    try:action()
    except (AssertionError,RuntimeError,ConnectionResetError):return True
    raise AssertionError('unsafe path passed')
def fixtures(tmp):
    good=dict(peer=1234,birth=12345,kind='socket',start=g.time.time()-1,end=g.time.time()+7200,
        address='tsr-v5-fixture',receipt='cpu',approval='cpu')
    ps=[Mock(pid=x,poll=lambda:None)for x in [1,2]]
    def snap(used=0,pids=()):return [dict(uuid=u,pids=list(pids),used=used)for u in g.UIDS]
    def chars(pid):
        return {2138612:['/mnt/kcl/tjy/projects/plasticity/watchdog_hold_0_1.py'],111:['/mnt/kcl/tjy/projects/plasticity/engineering/wave8/new.py'],112:['/unrelated/wave8/server'],113:['/mnt/kcl/tjy/projects/plasticity/engineering/wave7/new.py']}.get(pid,[])
    with patch.object(g,'command',chars),patch.object(g,'pidstart',lambda pid:614007989 if pid==2138612 else 12345),patch.object(g,'cwd',lambda pid:''),patch.object(g.select,'select',lambda *args:([1] if args[-1] else [],[],[])),patch.object(g.time,'sleep',lambda t:None):
        wrong=dict(good,peer=12)
        must_fail(lambda:g.wait_go(Peer([b'GO\n']),ps,wrong,tmp))
        must_fail(lambda:g.wait_go(Peer([b'GO\\n']),ps,{**good,'end':0},tmp))
        partial=Peer([b'G',b''])
        with patch.object(g.socket,'socket',return_value=partial)as s:
            must_fail(lambda:g.connect_grant(good,ps,tmp));assert s.call_count==1 and partial.closed
        failing=Peer([b'']);lost=Peer([socket.timeout()]);success=Peer([b'G',b'O\n'])
        seen=[]
        def dev():
            assert not success.stream
            seen.append('free')
            return snap()
        def send(p,b):
            assert seen==['free','free']and b==b'G';return [g.time.time()]*2
        with patch.object(g.socket,'socket',side_effect=[failing,lost,success]):
            grant,live=g.trigger(good,ps,dev,send,tmp)
            assert grant['attempts']==3 and live==success and not success.closed and lost.closed and failing.closed
            assert all(x.sent==[b'READY\n']for x in (failing,lost,success))
        busy=Peer([b'GO\n'])
        with patch.object(g.socket,'socket',return_value=busy):
            must_fail(lambda:g.trigger(good,ps,lambda:snap(260*2**20,[112]),send,tmp))
            assert busy.closed
        assert not g.vacant(snap(100*2**20))and not g.vacant(snap(0,[2]))
        assert g.own_foreign(snap(0,[1,2]),ps)==[[2],[1]]
        assert g.classify([55,2138612],grant)==2138612 and g.classify([111],grant)==111
        assert g.classify([112],grant)is None and g.classify([113],grant)is None
        assert g.classify([113],{'binding':{'owners':{'113':12345}}})==113
        assert g.classify([113],{'binding':{'owners':{'113':12346}}})is None
        seq=iter([OSError('telemetry'),snap(105*2**20,[1]),snap(),snap(1024*2**20,[111]),snap(1024*2**20,[111])])
        def get():
            x=next(seq)
            if isinstance(x,Exception):raise x
            assert success.closed==bool(x[0]['pids']==[111])
            return x
        path=tmp/'devices';path.mkdir()
        ts=g.time.time()
        with patch.object(lease,'ram',lambda:230),patch.object(g,'ancestry',lambda pid:[pid]),patch.object(lease,'classify',g.classify),patch.object(lease.time,'time',side_effect=iter([ts+i for i in range(8)])):
            proof=lease.return_read(get,tmp,grant,success,ts,[1,2])
        assert proof['confirmed'] and proof['free_read']<=proof['closed']<=proof['upstream_at']
        assert success.closed and proof['last']['owners']=={u:[111]for u in g.UIDS}
        return dict(fixture=True,ack='peer pid,uid,birth',expiry=True,pre_go_reconnect=2,partial_no_retry=True,
                  strict_vacancy=True,pre_go_telemetry=0,keepalive=True,foreign_fail_closed=True,
                  owners=['wave8','watchdog','pinned owner'],rejected_other_project_and_wave=True,release_before_close=True,physical_gpu_calls=0)
if __name__=='__main__':
    g.clear_devices()
    with tempfile.TemporaryDirectory(dir=g.D/'checks') as td:
        result=fixtures(Path(td));g.write(g.D/'checks/socket-fixture.json',result);print(g.compact(result))
