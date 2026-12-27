"""Resume only verified publisher URLs; ranges have strict Content-Range and whole-shard SHA."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import urllib.request,subprocess,re,hashlib,os,time,shutil,json
root=Path(__file__).resolve().parents[1]; repo=root/'source-metadata/modelscope.git'; model=root/'assets/qwen'
cache=root/'source-metadata/range-cache';cache.mkdir(exist_ok=True)
rev='3957bf39753cf01f98f6560295c4811c2b5df001'
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(8<<20),b''):h.update(b)
    return h.hexdigest()
def retrieve(job):
    name,start,end,size=job; target=cache/f'{name}.{start}-{end}'
    if target.exists() and target.stat().st_size==end-start+1:return
    url=f'https://modelscope.cn/models/Qwen/Qwen2.5-14B-Instruct/resolve/{rev}/{name}'
    for attempt in range(4):
        try:
            req=urllib.request.Request(url,headers={'Range':f'bytes={start}-{end}','Accept-Encoding':'identity'})
            op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with op.open(req,timeout=60) as r:
                if not r.geturl().startswith('https://') or r.status!=206 or r.headers['Content-Range']!=f'bytes {start}-{end}/{size}':raise ValueError('range header mismatch')
                with target.with_name(target.name+'.download').open('wb') as f:
                    # One independent temporary file per range, including its endpoints.
                    shutil.copyfileobj(r,f,1024*1024)
            assert target.with_name(target.name+'.download').stat().st_size==end-start+1
            target.with_name(target.name+'.download').replace(target)
            return
        except Exception as e:
            print('range',name,start,attempt,type(e).__name__,str(e)[:70],flush=True)
            if attempt==3:raise
            time.sleep(1+attempt)
jobs=[];names=[]
for i in range(1,9):
    name=f'model-{i:05}-of-00008.safetensors';fin=model/name
    if fin.exists():continue
    raw=subprocess.check_output(['git','--git-dir='+str(repo),'show',rev+':'+name]).decode()
    pin=re.search(r'sha256:([a-f0-9]{64})',raw)[1];sz=int(re.search(r'size (\d+)',raw)[1])
    part=fin.with_suffix('.part');start=part.stat().st_size if part.exists() else 0
    rr=[(name,a,min(sz-1,a+(32<<20)-1),sz) for a in range(start,sz,32<<20)]
    names.append((fin,part,rr,sz,pin));jobs.extend(rr)
print('direct ranges',len(jobs),'pending bytes',sum(b-a+1 for _,a,b,n in jobs),flush=True)
with ThreadPoolExecutor(max_workers=28) as pool:
    for i,_ in enumerate(pool.map(retrieve,jobs),1):
        if i%48==0:print('verified range headers and sizes',i,time.time(),flush=True)
for fin,part,rr,sz,pin in names:
    with part.open('ab') as f:
        for name,a,b,_ in rr:
            assert f.tell()==a;chunk=cache/f'{name}.{a}-{b}'
            with chunk.open('rb') as r:shutil.copyfileobj(r,f,4<<20)
    assert part.stat().st_size==sz and sha(part)==pin
    part.rename(fin);print('verified',fin.name,pin,flush=True)
    for name,a,b,_ in rr:(cache/f'{name}.{a}-{b}').unlink()
