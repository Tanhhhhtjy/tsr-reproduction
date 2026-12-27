"""Fetch upstream-pinned build inputs into an isolated wheelhouse using server-direct HTTPS."""
from concurrent.futures import ThreadPoolExecutor
import json,hashlib,os,sys
from pathlib import Path
from urllib.parse import urlparse
from packaging.tags import sys_tags
from packaging.utils import parse_wheel_filename
import requests
assert sys.flags.isolated
root=Path(__file__).resolve().parents[1]
tagrank={t:i for i,t in enumerate(sys_tags())}
pkgs=dict(numpy='2.0.2',transformers='4.46.3',tokenizers='0.20.3',datasets='2.21.0',accelerate='1.1.1',peft='0.13.2',trl='0.12.2',tensorboard='2.20.0',scipy='1.15.3',evaluate='0.4.0',deepspeed='0.15.4')
pkgs['huggingface-hub']='0.26.2'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
 return h.hexdigest()
def one(item):
 n,v=item
 with requests.Session() as s:
  s.trust_env=False
  r=s.get(f'https://pypi.org/pypi/{n}/{v}/json',timeout=(8,30));r.raise_for_status()
  options=[]
  for f in r.json()['urls']:
   if f['filename'].endswith('.whl'):
    ts=parse_wheel_filename(f['filename'])[3]
    if any(t in tagrank for t in ts):options.append((min(tagrank.get(t,999999) for t in ts),f['filename'],f))
   elif n=='deepspeed' and f['packagetype']=='sdist':options.append((1000000,f['filename'],f))
  _,name,f=min(options)
  dest=root/'staging'/name;expected=f['digests']['sha256']
  if not dest.exists():
   p=dest.with_suffix('.fetching')
   cached=next((q for q in (root/'cache/tmp').glob('pip-unpack-*/'+name) if q.stat().st_size==f['size'] and sha(q)==expected),None)
   if cached:os.link(cached,p)
   else:
    url='https://mirrors.huaweicloud.com/repository/pypi'+urlparse(f['url']).path
    with s.get(url,stream=True,timeout=(8,40)) as got:
     got.raise_for_status()
     with p.open('wb') as out:
      for c in got.iter_content(1<<20):out.write(c)
   if sha(p)!=expected:raise ValueError('incorrect package sha '+name)
   p.replace(dest)
  if sha(dest)!=expected:raise ValueError('stale package '+name)
  print('verified',name,expected,flush=True)
  return dict(file=name,sha256=expected,url=f['url'])
with ThreadPoolExecutor(8) as pool:output=list(pool.map(one,pkgs.items()))
(root/'wheel-verification.json').write_text(json.dumps(output,indent=2)+'\n')
