import sys,json,hashlib,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from panel import *
from contracts import partitions
def sha(p):
    obj=hashlib.sha256()
    with p.open('rb') as fp:
        for b in iter(lambda:fp.read(4<<20),b''):obj.update(b)
    return obj.hexdigest()
def run():
    old=read(REF/'evidence/model-files.json')
    for path,r in old.items():
        f=ROOT/path
        assert f.stat().st_size==r['bytes'] and sha(f)==r['sha256'],path
    commit=read(CAL/'formal/checkpoints/1277/commit.json')
    assert commit['step']==1277 and commit['files']['adapter_model.safetensors']==old[str((CAL/'formal/checkpoints/1277/adapter_model.safetensors').relative_to(ROOT))]['sha256']
    assert sha(OASST)==read(CAUSAL/'work/oasst.gz.source.json')['sha256']
    rows=read(E/'objective.json')
    for n,v in partitions(rows).items():(E/(n+'.json')).write_text(serialize(v))
    (E/'asset-check.json').write_text(serialize(dict(all_files_rehashed=len(old),total_bytes=sum(r['bytes'] for r in old.values()),model_manifest_sha=sha(REF/'evidence/model-files.json'),adapter_step=commit['step'],adapter_sha=commit['files']['adapter_model.safetensors'],base_revision=read(REF/'protocol-draft.json')['models']['base']['revision'],public_file_sha=sha(OASST),forward_calls=0,gpu_leases=0)))
if __name__=='__main__':run()
