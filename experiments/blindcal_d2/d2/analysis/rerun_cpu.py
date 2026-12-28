"""Recompute the frozen observations into a new temporary CPU directory. No output written to the evidence tree."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parent.parent/'src'))
from base import *
import tempfile,contextlib,io
from unittest.mock import patch
import raw_replay,verify,primary,lease,mechanism
def check(full):
    clear_devices();verify_pin()
    original=D/'tables'
    reference=read(original/'verification.json')
    def without(d):return {k:v for k,v in d.items()if k!='utc'}
    assert reference['protocol']==pin() and reference['success']
    with tempfile.TemporaryDirectory(dir=D/'scratch')as parent,contextlib.ExitStack() as stack:
        tmp=Path(parent)
        # Only writes of the observer modules are redirected. The raw evidence tree stays read-only.
        def redirect(path,obj):
            assert path.parent in (original,tmp) or path==D/'lease-final.json'
            write(tmp/path.name,obj)
        for mod in [raw_replay,primary,verify,mechanism,lease]:stack.enter_context(patch.object(mod,'write',redirect))
        stack.enter_context(patch.object(verify,'out',tmp))
        stack.enter_context(patch.object(mechanism,'tab',tmp))
        with contextlib.redirect_stdout(io.StringIO()):
            if full:raw_replay.replay()
            else:
                for f in ['independent-raw.json','independent-directions.json']:
                    (tmp/f).symlink_to(original/f)
            primary.score();verify.verify();mechanism.analyze();lease.audit()
        digests={}
        for t in sorted(tmp.iterdir()):
            source=(D if t.name=='lease-final.json'else original)/t.name
            if t.name=='verification.json':assert without(read(t))==without(reference)
            else:assert hashfile(t)==hashfile(source),t.name
            digests[t.name]=hashfile(source)
        assert len(digests)>=12
        print(compact(dict(mode=('full-raw'if full else 'sealed-raw-decoder'),route=read(tmp/'metrics.json')['route'],
                           protocol=pin(),verified_files=len(digests),digests=digests)))
if __name__=='__main__':check('--full' in sys.argv)
