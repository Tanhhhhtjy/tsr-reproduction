"""Hash exact local dependencies, without deserializing weights; stdout is the receipt."""
import hashlib
import json
from pathlib import Path
root=Path(__file__).resolve().parents[2]
vis=root/'judge-visibility-probe-20261129'
cal=root/'judge-qwen-cal-20261130'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as fh:
        for chunk in iter(lambda:fh.read(8*1024*1024),b''):h.update(chunk)
    return h.hexdigest()
pins=json.loads((cal/'evidence/pins.json').read_text())
weights=vis/'assets/qwen'
rows={}
for p,s in pins.items():
    path=Path(p)
    if path.parent!=weights:continue
    assert sha(path)==s,path.name
    rows[str(path.relative_to(root.parent))]={'sha256':s,'bytes':path.stat().st_size}
adapter=cal/'formal/checkpoints/1277'
commit=json.loads((adapter/'commit.json').read_text())
assert commit['step']==1277
for name in ('adapter_model.safetensors','adapter_config.json'):
    s=sha(adapter/name)
    assert s==commit['files'][name]
    rows[str((adapter/name).relative_to(root.parent))]={'sha256':s,'bytes':(adapter/name).stat().st_size}
assert len(list(weights.glob('model-*.safetensors')))==8
print(json.dumps(rows,indent=2))
