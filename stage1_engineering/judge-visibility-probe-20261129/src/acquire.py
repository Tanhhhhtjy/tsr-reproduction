"""Fetch allowlisted model assets without executing remote code. Run with python -IB."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,re,subprocess,time
root=Path(__file__).resolve().parents[1]
repo=root/'source-metadata/modelscope.git'
out=root/'assets/qwen'
rev='3957bf39753cf01f98f6560295c4811c2b5df001'
def git(*args):
    return subprocess.check_output(['git','--git-dir='+str(repo),*args])
def sha(path):
    dig=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(8<<20),b''):dig.update(block)
    return dig.hexdigest()
def fetch(filename):
    blob=git('show',rev+':'+filename)
    dest=out/filename
    if filename.endswith('.safetensors'):
        m=re.fullmatch(rb'version https://git-lfs.github.com/spec/v1\noid sha256:([a-f0-9]{64})\nsize ([0-9]+)\n',blob)
        pin=m[1].decode();size=int(m[2]);temp=dest.with_suffix('.part')
        if not dest.exists():
            url='https://modelscope.cn/models/Qwen/Qwen2.5-14B-Instruct/resolve/'+rev+'/'+filename
            proc=subprocess.run(['curl','-q','--noproxy','*','--proto','=https','--proto-redir','=https','--retry','2','--connect-timeout','12','--speed-limit','16384','--speed-time','60','--fail','--silent','--show-error','--location','--continue-at','-','--output',str(temp),url])
            proc.check_returncode()
            assert temp.stat().st_size==size and sha(temp)==pin
            temp.rename(dest)
        else:assert dest.stat().st_size==size and sha(dest)==pin
    else:
        oid=git('rev-parse',rev+':'+filename).decode().strip()
        assert hashlib.sha1(b'blob '+str(len(blob)).encode()+b'\0'+blob).hexdigest()==oid
        if not dest.exists():dest.write_bytes(blob)
        size=len(blob);pin=hashlib.sha256(blob).hexdigest();assert sha(dest)==pin
    print(time.time(),filename,size,pin,flush=True)
    return dict(file=filename,size=size,sha256=pin)
assert git('rev-parse','HEAD').decode().strip()==rev
small=['config.json','generation_config.json','model.safetensors.index.json','tokenizer.json','tokenizer_config.json','merges.txt','vocab.json','README.md','LICENSE']
started=time.time()
meta=[fetch(n) for n in small]
with ThreadPoolExecutor(max_workers=8) as executor:
    meta+=list(executor.map(fetch,[f'model-{i:05}-of-00008.safetensors' for i in range(1,9)]))
(root/'evidence/qwen-acquisition.json').write_text(json.dumps(dict(started=started,finished=time.time(),repository='Qwen/Qwen2.5-14B-Instruct',revision=rev,transport='publisher ModelScope git blobs + ModelScope LFS HTTPS and HF-mirror pinned HTTP range data; both direct with no proxy', mirror_content_revision='cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8', timing_scope='started and finished delimit this final per-file verification invocation; first acquisition and transfer times are in acquire.log, ranges.log and prefetch.log',files=meta),indent=2)+'\n')
