"""Resume four content-addressed PR1 shards using server-direct pinned HTTPS ranges."""
import concurrent.futures
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import threading
import time
import requests

if not sys.flags.isolated:raise SystemExit('python -I required')
root=Path(__file__).resolve().parents[1]; project=root.parents[2]
run=next((project/'tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/runs').glob('tsr-llama31-8b-cap2500-judge0-1113a'))
m=json.loads((run/'provenance/base-model-manifest.json').read_bytes())
tree={x['Name']:x for x in json.loads((root/'logs/ms_tree.json').read_bytes())['Data']['Files']}
rev='24ce1d3ac24d46a14b16dcb666c4fdd9147b87ea'
stamp=lambda:datetime.datetime.now().astimezone().isoformat()
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for buf in iter(lambda:f.read(4<<20),b''):h.update(buf)
    return h.hexdigest()
lock=threading.Lock()
def log(*args):
    with lock:print(stamp(),*args,flush=True)
def download(job):
    item,part,start,end=job
    base=item['file']; url=f'https://modelscope.cn/api/v1/models/LLM-Research/Meta-Llama-3.1-8B/repo'
    mark=part.with_name(f'{base}.{start}.{end}.done')
    if mark.is_file():return
    for attempt in range(4):
        try:
            with requests.Session() as session:
                session.trust_env=False
                with session.get(url,params={'Revision':rev,'FilePath':base},headers={'Range':f'bytes={start}-{end}','Accept-Encoding':'identity'},stream=True,timeout=(8,60)) as r:
                    if r.status_code!=206 or r.headers.get('Content-Range')!=f'bytes {start}-{end}/{item["bytes"]}':
                        raise IOError(f'unexpected HTTP {r.status_code} or content range {r.headers.get("Content-Range")}')
                    pos=start
                    with part.open('r+b',buffering=0) as f:
                        f.seek(start)
                        for block in r.iter_content(1<<20):
                            if pos+len(block)>end+1:raise IOError('oversized range')
                            f.write(block);pos+=len(block)
                        if pos!=end+1:raise IOError('short range')
                mark.touch();log(base,start,end,'received');return
        except (requests.RequestException,OSError) as e:
            log(base,start,end,'attempt',attempt+1,type(e).__name__,str(e).split('?')[0][:120]);time.sleep(2+attempt)
    raise IOError(f'range failed {base} {start}-{end}')
def main():
    started=stamp(); jobs=[];summ=[]
    for x in m['files']:
        name=x['file']; dest=root/'base'/name
        if not name.endswith('.safetensors'):
            if digest(dest)!=x['sha256']:raise ValueError('metadata hash mismatch '+name)
            summ.append(dict(file=name,sha256=x['sha256'],bytes=x['bytes'],source=m['mirror_id'],revision=m['mirror_revision']))
            continue
        tr=tree[name]
        if (tr['Sha256'],tr['Size'],tr['Revision'])!=(x['sha256'],x['bytes'],rev):raise ValueError('mirror manifest mismatch '+name)
        part=root/'staging'/(name+'.part');state=part.with_suffix('.ranges.json')
        if dest.is_file() and digest(dest)==x['sha256']:continue
        if state.is_file():start=json.loads(state.read_text())['prefix']
        else:
            start=part.stat().st_size if part.exists() else 0
            if start>x['bytes']:raise ValueError('invalid resume offset')
            state.write_text(json.dumps({'prefix':start}))
        with part.open('ab') as f:f.truncate(x['bytes'])
        for a in range(start,x['bytes'],32<<20):jobs.append((x,part,a,min(x['bytes'],a+(32<<20))-1))
    with concurrent.futures.ThreadPoolExecutor(8) as workers:
        for _ in workers.map(download,jobs):pass
    for x in m['files']:
        if not x['file'].endswith('.safetensors'):continue
        dest=root/'base'/x['file']
        part=root/'staging'/(x['file']+'.part')
        path=dest if dest.exists() else part
        got=digest(path)
        if got!=x['sha256']:
            log('HASH MISMATCH',x['file'],got,x['sha256']);raise ValueError('stop: mismatched weights')
        if path!=dest:part.replace(dest)
        summ.append(dict(file=x['file'],sha256=got,bytes=x['bytes'],source='ModelScope LLM-Research/Meta-Llama-3.1-8B',revision=rev))
        log('VERIFIED',x['file'],got)
    index=json.loads((root/'base/model.safetensors.index.json').read_text())
    if set(index['weight_map'].values())!={x['file'] for x in summ if x['file'].endswith('.safetensors')}:raise ValueError('index shard set mismatch')
    (root/'base-verification.json').write_text(json.dumps(dict(start=started,end=stamp(),official_revision=m['official_revision'],files=summ),indent=2)+'\n')
if __name__=='__main__':main()
