"""Download only manifest-pinned model assets; trust only length and SHA-256."""
import concurrent.futures
import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import requests

if not sys.flags.isolated: raise SystemExit('python -I required')
root=Path(__file__).resolve().parents[1]
project=root.parents[2]
run=project/'tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/runs/tsr-llama31-8b-cap2500-judge0-1113a'
m=json.loads((run/'provenance/base-model-manifest.json').read_bytes())
official=m['official_model_id'];mirror=m['mirror_id'];tfile=Path.home()/'.hf_token'
token=tfile.read_text().strip() if tfile.is_file() else None
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(4<<20),b''): h.update(block)
    return h.hexdigest()
def fetch(item):
    name=item['file']; target=root/'base'/name
    if Path(name).name!=name or target.is_symlink(): raise ValueError('invalid asset path')
    if target.is_file() and target.stat().st_size==item['bytes'] and digest(target)==item['sha256']:
        return dict(file=name,sha256=item['sha256'],bytes=item['bytes'],verified=True,source='staged')
    tmp=root/'staging'/(name+'.part')
    for repo,revision in [(official,m['official_revision']),(mirror,m['mirror_revision'])]:
        url=f'https://huggingface.co/{repo}/resolve/{revision}/{name}'
        for attempt in range(3):
            pos=tmp.stat().st_size if tmp.exists() else 0
            if pos==item['bytes']:break
            headers={'Accept-Encoding':'identity'}
            if repo==official and token:headers['Authorization']='Bearer '+token
            if pos:headers['Range']=f'bytes={pos}-'
            try:
                with requests.get(url,headers=headers,timeout=(10,60),stream=True,params={'download':'true','stage1':str(attempt)+'-'+str(pos)}) as r:
                    print(name,repo,'request',attempt,'offset',pos,'HTTP',r.status_code,flush=True)
                    if r.status_code in (401,403,404):break
                    if r.status_code not in (200,206):continue
                    if r.status_code==206 and not r.headers.get('Content-Range','').startswith(f'bytes {pos}-'):
                        raise RuntimeError('unmatched transfer range '+name)
                    mode='ab' if pos and r.status_code==206 else 'wb'
                    with tmp.open(mode) as f:
                        for block in r.iter_content(chunk_size=1<<20):
                            if f.tell()+len(block)>item['bytes']:raise ValueError('asset larger than manifest '+name)
                            f.write(block)
            except requests.RequestException as e:
                print(name,repo,'transport',type(e).__name__,flush=True)
                continue
        if tmp.exists() and tmp.stat().st_size==item['bytes']:
            got=digest(tmp)
            if got!=item['sha256']:
                print('HASH MISMATCH',name,'expected',item['sha256'],'actual',got,flush=True)
                raise ValueError('asset hash mismatch '+name)
            tmp.replace(target)
            print('VERIFIED',name,item['bytes'],got,flush=True)
            return dict(file=name,bytes=item['bytes'],sha256=got,verified=True,source=repo,revision=revision)
    raise RuntimeError('asset unavailable or incomplete '+name)
def main():
    stamp=datetime.datetime.now().astimezone().isoformat()
    print('started',stamp,'official',m['official_revision'],'recorded mirror',m['mirror_revision'],flush=True)
    files=m['files'];small=[f for f in files if not f['file'].endswith('.safetensors')]
    large=[f for f in files if f not in small]
    out=[]
    for group in (small,large):
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as workers:
            out+=list(workers.map(fetch,group))
    if set(json.loads((root/'base/model.safetensors.index.json').read_bytes())['weight_map'].values())!={f['file'] for f in large}:raise ValueError('weight index mismatch')
    (root/'base-verification.json').write_text(json.dumps(dict(start=stamp,end=datetime.datetime.now().astimezone().isoformat(),files=out),indent=2)+'\n')
if __name__=='__main__':main()
