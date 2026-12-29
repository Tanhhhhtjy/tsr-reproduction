"""Only anonymous local socketpair, testing the production READY, GO and connection lifetime."""
import sys, os, socket, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import socket_measure as s
from unittest.mock import patch
def check():
    s.clear_devices()
    assert int(s.SOCKET_END)==1798508100
    for fake,ok in [(b'GO\n',True),(b'NO\n',False)]:
        a,b=socket.socketpair()
        class Client:
            def __getattr__(self,n):return getattr(a,n)
            def connect(self,target):
                assert target==s.NAME and target[0]=='\0'
        try:
            b.sendall(fake)
            with patch.object(s,'PEER_PID',os.getpid()),patch.object(s.socket,'socket',return_value=Client()),patch.object(s.time,'time',return_value=s.SOCKET_END-20):
                try:fd,meta=s.connect_offer()
                except RuntimeError:assert not ok
                else:
                    assert ok and s.linked(fd)
                    assert meta['controller']==meta['peer']==os.getpid()
                    assert meta['reply']=='GO' and meta['socket_id']==s.th(s.NAME)
                    assert a.fileno()>=0
                assert b.recv(6)==b'READY\n'
                b.close()
                if ok:assert not s.linked(fd)
        finally:
            a.close();b.close()
    print(json.dumps(dict(positive=1,negative=1,detects_close=True,real_connection=False,gpu=False,controller=s.hashfile(s.__file__))))
if __name__=='__main__':check()
