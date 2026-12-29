"""Apply kernel Landlock read restrictions before importing the model runner."""
import ctypes as C,os,sys
from pathlib import Path
def restrict(paths):
    libc=C.CDLL(None,use_errno=True)
    def call(n,*args):
        rc=libc.syscall(n,*args)
        if rc<0:raise OSError(C.get_errno(),os.strerror(C.get_errno()))
        return rc
    class Rules(C.Structure):_fields_=[('access',C.c_uint64)]
    class Beneath(C.Structure):
        _pack_=1
        _fields_=[('access',C.c_uint64),('fd',C.c_int32)]
    abi=call(444,0,0,1); rights=(1<<2)|(1<<3)
    rules=Rules(rights);rs=call(444,C.byref(rules),C.sizeof(rules),0)
    for path in paths:
        path=Path(path)
        if not path.exists():continue
        fd=os.open(path,os.O_PATH|os.O_CLOEXEC);attr=Beneath(rights if path.is_dir() else 1<<2,fd)
        try:call(445,rs,1,C.byref(attr),0)
        finally:os.close(fd)
    assert libc.prctl(38,1,0,0,0)==0;call(446,rs,0);os.close(rs)
    def no_network(event,args):
        if event=='socket.connect' and isinstance(args[1],tuple):raise PermissionError('offline')
    sys.addaudithook(no_network);return abi
