"""CPU file integrity check only. No model class, device, or deserialization."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from packet import ROOT,ENG,HOME,emit,read,filehash,digest
import json
j=ENG/'judge-joint-cal-20261203'
p=read(j/'protocol-draft.json');manifest=ENG/'judge-reference-interface-20261202/evidence/model-files.json'
base={k:v for k,v in read(manifest).items() if (ROOT/k).parent==ROOT/p['model']['path']}
base_pin=digest(json.dumps(base,sort_keys=True,separators=(',',':')))
assert len(base)==17 and base_pin==p['model']['base_manifest_sha256']
for k,x in base.items():
    assert (ROOT/k).stat().st_size==x['bytes'] and filehash(ROOT/k)==x['sha256']
cp=j/'formal/checkpoints/1277'
commit=read(cp/'commit.json');assert commit['step']==1277
adapter={str((cp/k).relative_to(ROOT)):filehash(cp/k) for k in commit['files'] if k in ('adapter/adapter_model.safetensors','adapter/adapter_config.json')}
assert all(commit['files'][str((ROOT/k).relative_to(cp))]==v for k,v in adapter.items())
assert adapter[str((cp/'adapter/adapter_model.safetensors').relative_to(ROOT))]=='251abc63e14eccf8566ce4ab1416d3686c1891d885954248bbb4593819b0f62b'
emit(HOME/'checks/assets.json',dict(base_manifest_sha256=base_pin,base_files=base,base_revision=p['model']['revision'],adapter=adapter,commit_file_sha256=filehash(cp/'commit.json'),weights_loaded=False))
