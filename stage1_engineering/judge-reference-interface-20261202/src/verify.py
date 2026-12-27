"""Read-only integrity entry point; use --deep for streaming all model weights."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from protocol import make
from freeze import export
from test_contract import main as test_contract
def verify():
    p=RUN/'protocol-draft.json'
    assert p.read_bytes()==(json.dumps(make(),ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    proto=read(p)
    for file,h in proto['static_files'].items():assert sha(ROOT/file)==h,file
    for f,h in read(EV/'historical-input-pins.json').items():assert sha(ROOT/f)==h,f
    for f,h in read(EV/'sample-audit.json')['source_pins'].items():assert sha(ROOT/f)==h,f
    deep='--deep' in sys.argv
    for f,row in read(EV/'model-files.json').items():
        p0=ROOT/f;assert p0.stat().st_size==row['bytes']
        if deep:assert sha(p0)==row['sha256'],p0
    assert read(EV/'model-files.json')==read(OLD/'evidence/model-files.json')
    assert len([a for a in read(EV/'model-files.json') if 'model-000' in a])==8
    assert proto['gates']['REGRESSION']['frozen_original']==read(OLD/'protocol-draft.json')['gates']['regression_for_each_admitted_interface']
    assert proto['gates']['POOL']['frozen_original']==read(CAL/'protocol-draft.json')['measurement']['pool']
    assert {r['row'] for r in read(SELF/'amended/audit/exclusions.json')}=={8789,8974,8981}
    export(check=True);test_contract()
    print(json.dumps(dict(protocol_sha256=sha(p),source_bindings=len(proto['static_files']),pinned_history_files=len(read(EV/'historical-input-pins.json')),deep_model_hashes=deep,passed=True),indent=2))
if __name__=='__main__':verify()
