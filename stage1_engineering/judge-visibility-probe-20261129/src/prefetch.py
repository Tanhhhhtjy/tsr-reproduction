"""Prefetch remaining tail ranges from a revision-pinned HTTPS mirror. Whole-file trust remains the publisher LFS SHA."""
import subprocess,re,os,time,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parents[1];cache=root/'source-metadata/range-cache';src=root/'source-metadata/modelscope.git'
ms='3957bf39753cf01f98f6560295c4811c2b5df001';hf='cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8'
tasks=[]
for i in range(8,0,-1):
 name=f'model-{i:05}-of-00008.safetensors';fin=root/'assets/qwen'/name
 if fin.exists():continue
 ptr=subprocess.check_output(['git','--git-dir='+str(src),'show',ms+':'+name])
 prefix='https://hf-mirror.com/Qwen/Qwen2.5-14B-Instruct/'
 pin=subprocess.check_output(['curl','-q','--noproxy','*','-fsSL','--connect-timeout','6','--max-time','20',prefix+'raw/'+hf+'/'+name])
 assert pin==ptr
 size=int(re.search(rb'size (\d+)',ptr)[1])
 start=fin.with_suffix('.part').stat().st_size
 for a in reversed(range(start,size,32<<20)):
    tasks.append((name,a,min(a+(32<<20)-1,size-1),size))
def fetch(t):
 name,a,b,size=t
 dst=cache/f'{name}.{a}-{b}';tmp=dst.with_name(dst.name+'.mirror');url=prefix+'resolve/'+hf+'/'+name+'?range_start='+str(a)
 if dst.exists() or (root/'assets/qwen'/name).exists() or dst.with_name(dst.name+'.download').exists():return
 pr=subprocess.run(['curl','-q','--noproxy','*','--proto','=https','--proto-redir','=https','--silent','--show-error','--fail','-L','--max-time','55','--connect-timeout','5','-r',f'{a}-{b}','-D','-','-o',str(tmp),url],capture_output=True)
 header=f'content-range: bytes {a}-{b}/{size}'.encode()
 if pr.returncode==0 and header in pr.stdout.lower() and tmp.stat().st_size==b-a+1:
    if dst.exists():tmp.unlink()
    else:tmp.replace(dst)
 elif tmp.exists():tmp.unlink()
with ThreadPoolExecutor(max_workers=18) as pool:
 for i,_ in enumerate(pool.map(fetch,tasks),1):
    if i%64==0:print(i,time.time(),flush=True)
