"""Open public, revision-pinned train splits as inert data. No dataset loader code."""
import hashlib
import json
from pathlib import Path
import shutil
import urllib.request
from urllib.parse import urlsplit

W=Path(__file__).resolve().parents[1]
GSM='ea82612ea9582142387730c793eb67d3b12849002bc0b7fa6f8efafa7351419d'
GR='e53f048856ff4f594e959d75785d2c2d37b678ee'
MR='0530c78699ea5e8eb5530600900e1f328b48acad'
MATH='eca6e667f4305dd5e5ba09b4fd55e7f3174a0fbe361cdfd4c44758b593a76933'
def pin(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    local=Path('/mnt/data/hf_cache/hub/datasets--openai--gsm8k/snapshots')/GR/'main/train-00000-of-00001.parquet'
    assert pin(local)==GSM
    g=W/'raw/gsm/train.parquet'
    if not g.exists():shutil.copyfile(local,g)
    assert pin(g)==GSM
    m=W/'raw/math/train.parquet'
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base='https://hf-mirror.com';repo='DigitalLearningGmbH/MATH-lighteval'
    meta=base+'/api/datasets/'+repo+'/tree/'+MR+'/data?expand=true'
    with op.open(meta,timeout=15) as r:entry=next(e for e in json.load(r) if e['path']=='data/train-00000-of-00001.parquet')
    assert entry['lfs']['oid']==MATH
    url=base+'/datasets/'+repo+'/resolve/'+MR+'/'+entry['path']
    if not m.exists():
        with op.open(url,timeout=30) as r:buf=r.read(entry['lfs']['size']+1)
        assert len(buf)==entry['lfs']['size'] and hashlib.sha256(buf).hexdigest()==MATH
        m.write_bytes(buf)
    assert pin(m)==MATH
    (W/'public-inputs.json').write_text(json.dumps(dict(gsm=dict(repo='openai/gsm8k',revision=GR,file=str(local),sha256=GSM),math=dict(repo=repo,url=url,revision=MR,tree_url=meta,sha256=MATH,lfs=entry['lfs']),split='train',loader='pyarrow.parquet, no executable dataset scripts'),indent=2)+'\n')
    print('verified GSM8K + MATH public train files',flush=True)
if __name__=='__main__':main()
