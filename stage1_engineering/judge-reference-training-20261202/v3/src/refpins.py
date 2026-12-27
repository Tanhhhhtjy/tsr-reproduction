import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def check_interface():
    v2=read(OLD/'protocol-draft-v2.json')
    assert sha(OLD/'protocol-draft-v2.json')=='059c0b6c2b669439138207557968013ce8b4d1e06e0ba63423f2dd63b3dc6fea'
    for k,val in v2['pins'].items():
        if k.endswith(('/renderer.py','/reference_v2.py','/gate.py','/interface.py','/layout.py')):
            assert sha(ROOT/k)==val,k
    return True
