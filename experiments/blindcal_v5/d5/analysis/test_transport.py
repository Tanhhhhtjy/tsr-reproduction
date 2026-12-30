"""No hardware or live socket. Assert the second reading, continuity and exit ordering."""
import sys,tempfile,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import transport as t
def sample(p=0):
    return [dict(uuid=u,pids=[p] if p else [],used=int(bool(p))*2**30)for u in t.UIDS]
def mock(two,*etc):
    assert two()==sample(113)
    assert two()==sample(112)
    assert two()==sample()
    return 'passed'
s=iter([sample(113),sample(),sample(112),sample(),sample()])
with tempfile.TemporaryDirectory(dir=t.A)as td,patch.object(t,'ORIGINAL',mock):
    d=Path(td);(d/'devices').mkdir()
    assert t.double_vacant(lambda:next(s),d,None,None,None,None)=='passed'
    rows=[json.loads(q)for q in (d/'devices/double-release.jsonl').read_text().splitlines()]
    assert [q['vacant']for q in rows]==[False,True]
    assert all(q['first']<=q['second']for q in rows)
print(json.dumps(dict(simulation=True,busy_after_first_rejected=True,empty_twice=True,device_calls=0,transport=t.hashfile(t.A/'transport.py')),sort_keys=True))
