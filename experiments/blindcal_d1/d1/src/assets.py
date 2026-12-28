import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def audit():
    import importlib.metadata as md
    ensure(os.environ.get('CUDA_VISIBLE_DEVICES')=='')
    p=E/'judge-blind-checklist-20261227/checks/assets.json'
    ensure(hashfile(p)=='a655842885e03546eb60f711235fa1494f97a9fd1ddd09723e70707e4dcafb82')
    pin=read(p);result={}
    for name,(h,n,_) in pin['files'].items():
        f=MODEL/name
        ensure(f.parent==MODEL and f.stat().st_size==n and hashfile(f)==h,'Qwen asset '+name)
        result[name]=[h,n,f.stat().st_mtime_ns]
    versions={x:md.version(x) for x in pin['versions']}
    ensure(versions==pin['versions'] and not (MODEL/'adapter_config.json').exists() and sum(n.endswith('.safetensors')for n in result)==8)
    save(D/'checks/assets.json',dict(model='Qwen/Qwen2.5-14B-Instruct',files=result,versions=versions,python=str(PY),model_dir=str(MODEL),pinned_by=hashfile(p)))
    print('OK',len(result),versions)
if __name__=='__main__':audit()
