"""CPU entry point. Landlock all filesystem mutations to this engineering subtree."""
import ctypes as c
import os,sys,runpy
from pathlib import Path
src=Path(__file__).resolve().parent
run=src.parent
def restrict_writes():
    libc=c.CDLL(None,use_errno=True)
    def call(n,*args):
        rc=libc.syscall(n,*args)
        if rc<0:raise OSError(c.get_errno(),os.strerror(c.get_errno()))
        return rc
    class Rules(c.Structure):_fields_=[('rights',c.c_uint64)]
    class PathRule(c.Structure):
        _pack_=1
        _fields_=[('rights',c.c_uint64),('parent',c.c_int32)]
    abi=call(444,0,0,1)
    # WRITE_FILE, REMOVE*, MAKE*, REFER (v2), TRUNCATE (v3).
    if abi<1:raise RuntimeError('Landlock unavailable')
    rights=(1<<1)|sum(1<<i for i in range(4,13))
    if abi>=2:rights|=1<<13
    if abi>=3:rights|=1<<14
    rule=Rules(rights);fd=call(444,c.byref(rule),c.sizeof(rule),0)
    allowed=os.open(run,os.O_PATH|os.O_CLOEXEC)
    try:
        path=PathRule(rights,allowed);call(445,fd,1,c.byref(path),0)
        if libc.prctl(38,1,0,0,0):raise OSError(c.get_errno(),'no_new_privs')
        call(446,fd,0)
    finally:os.close(allowed);os.close(fd)
    return abi
if __name__=='__main__':
    assert os.environ['CUDA_VISIBLE_DEVICES']=='' and os.environ['HF_HUB_OFFLINE']=='1' and sys.flags.dont_write_bytecode
    module=sys.argv[1]
    allowed={'test_contract','static','verify','protocol','planning','freeze'}
    if module not in allowed:raise ValueError(module)
    restrict_writes()
    def offline(event,args):
        if event=='os.truncate' or (event=='open' and args[2] & (os.O_WRONLY|os.O_RDWR|os.O_TRUNC|os.O_CREAT|os.O_APPEND)):
            path=Path('/proc/self/fd/'+str(args[0])).resolve() if isinstance(args[0],int) else Path(os.fsdecode(args[0])).resolve()
            if run not in path.parents:raise PermissionError('outside static output scope')
        if event in ('socket.connect','socket.getaddrinfo'):raise PermissionError('offline static check')
    sys.addaudithook(offline)
    sys.argv=sys.argv[1:];sys.path.insert(0,str(src));runpy.run_path(str(src/(module+'.py')),run_name='__main__')
