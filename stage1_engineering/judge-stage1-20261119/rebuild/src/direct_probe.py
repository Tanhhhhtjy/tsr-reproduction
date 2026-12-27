"""Small direct-connect probes. Never send authorization or print signed URLs."""
import concurrent.futures
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
import requests
B=Path(__file__).resolve().parents[1]
model='LLM-Research/Meta-Llama-3.1-8B'
name='model-00001-of-00004.safetensors'
urls={'ms_tree':f'https://modelscope.cn/api/v1/models/{model}/repo/files?Revision=master&Recursive=true',
      'ms_revisions':f'https://modelscope.cn/api/v1/models/{model}/revisions',
      'ms_file':f'https://modelscope.cn/models/{model}/resolve/master/{name}',
      'hfmirror':f'https://hf-mirror.com/NousResearch/Meta-Llama-3.1-8B/resolve/1f47e50cdbe801ad8a5174156ec3a0655108fb9f/{name}',
      'ms_api':f'https://modelscope.cn/api/v1/models/{model}/repo?Revision=master&FilePath={name}',
      'hf':f'https://huggingface.co/NousResearch/Meta-Llama-3.1-8B/resolve/1f47e50cdbe801ad8a5174156ec3a0655108fb9f/{name}',
      'pypi':'https://pypi.org/pypi/vllm/0.6.4.post1/json',
      'github':'https://api.github.com/repos/Dao-AILab/flash-attention/releases/tags/v2.7.2.post1'}
def probe(arg):
    k,url=arg; s=requests.Session();s.trust_env=False; t=time.monotonic()
    try:
        meta=k in ('ms_tree','ms_revisions','pypi','github')
        headers={} if meta else {'Range':'bytes=0-65535','Accept-Encoding':'identity'}
        with s.get(url,headers=headers,stream=True,timeout=(5,12)) as r:
            if meta and r.status_code==200:
                data=r.json()
                if k.startswith('ms_'):(B/'logs'/(k+'.json')).write_text(json.dumps(data))
            else:
                buf=next(r.iter_content(65536),b'')
            return [k,r.status_code,r.headers.get('Content-Range'),round(time.monotonic()-t,2),urlsplit(r.url).hostname]
    except requests.RequestException as e:return [k,type(e).__name__,round(time.monotonic()-t,2)]
with concurrent.futures.ThreadPoolExecutor(8) as exe:
    for result in concurrent.futures.as_completed([exe.submit(probe,p) for p in urls.items()]):print(result.result(),flush=True)
