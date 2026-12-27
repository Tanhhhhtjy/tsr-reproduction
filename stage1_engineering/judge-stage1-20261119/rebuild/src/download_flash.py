import hashlib,json,os,sys,time
from pathlib import Path
import requests
b=Path(__file__).resolve().parents[1]
s=requests.Session();s.trust_env=False
api='https://api.github.com/repos/Dao-AILab/flash-attention/releases/assets/211819034'
meta=s.get(api,timeout=(10,30)).json()
name='flash_attn-2.7.2.post1+cu12torch2.5cxx11abiFALSE-cp310-cp310-linux_x86_64.whl'
if meta.get('name')!=name or meta.get('size')!=190160474:raise ValueError('upstream release mismatch')
out=b/'staging'/name
for url,headers in [(api,{'Accept':'application/octet-stream'}),(meta['browser_download_url'],{})]:
    try:
        with s.get(url,headers=dict(headers,**{'Accept-Encoding':'identity'}),params={'download':'1','v':str(int(time.time()))},timeout=(8,45),stream=True) as r:
            print('release HTTP',r.status_code,'type',r.headers.get('Content-Type'),flush=True)
            if r.status_code!=200 or 'json' in r.headers.get('Content-Type',''):continue
            tmp=out.with_suffix('.partial');h=hashlib.sha256()
            with tmp.open('wb') as f:
                for data in r.iter_content(1<<20):f.write(data);h.update(data)
            if tmp.stat().st_size!=meta['size']:raise IOError('short wheel')
            if meta.get('digest') and meta['digest']!='sha256:'+h.hexdigest():raise ValueError('wheel hash mismatch')
            tmp.replace(out);print('wheel',name,'bytes',meta['size'],'sha256',h.hexdigest(),flush=True);break
    except requests.RequestException as e:print('transport',type(e).__name__,flush=True)
else:raise SystemExit('no direct release route')
