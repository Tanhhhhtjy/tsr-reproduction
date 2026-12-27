from pathlib import Path
import hashlib,json,urllib.request as u,concurrent.futures as cf,html,re,urllib.parse
E=Path(__file__).resolve().parents[1]; rev='990b2711a36180dd19d9c94b8627844866f8982a'
op=u.build_opener(u.ProxyHandler({}))
base='https://hf-mirror.com'
def get(url):
 req=u.Request(url,headers={'User-Agent':'Mozilla/5.0'})
 with op.open(req,timeout=12) as f:return f.read()
spec=next(x for x in json.loads(get(base+'/api/datasets/nvidia/HelpSteer2/tree/'+rev+'?expand=true')) if x['path']=='README.md')
def grab(url):
 try:
  b=get(url)
  if hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==spec['oid']:return url,b
  if len(b)>30000 and b'preference' in b and b'data-props' in b:
   for part in re.findall(rb'data-props="([^"]+)"',b):
    data=json.loads(html.unescape(part.decode()))
    def walk(v):
     if isinstance(v,dict):
      for x in v.values():yield from walk(x)
     if isinstance(v,list):
      for x in v:yield from walk(x)
     if isinstance(v,str):yield v
    for t in walk(data):
     for text in (t,t+'\n'):
      raw=text.encode()
      if len(raw)==spec['size'] and hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==spec['oid']:return url,raw
  print('unmatched',url,len(b))
 except Exception as e: print(url,str(e),flush=True)
urls=[f'https://{host}/datasets/nvidia/HelpSteer2/{route}/{ref}/README.md{q}' for host,route,ref,q in [('hf-mirror.com','resolve','main','?download=true'),('hf-mirror.com','resolve',rev,'?download=true'),('huggingface.co','raw',rev,''),('hf-mirror.com','blob',rev,''),('hf-mirror.com','raw','main',''),('huggingface.co','resolve',rev,'?download=true')]]+['https://modelscope.cn/datasets/nv-community/HelpSteer2/resolve/master/README.md','https://hf-mirror.com/datasets/nvidia/HelpSteer2']
with cf.ThreadPoolExecutor(8) as ex:
 for a in cf.as_completed([ex.submit(grab,url) for url in urls]):
  result=a.result()
  if result:
   url,b=result;(E/'sources/README.md').write_bytes(b);(E/'card-source.json').write_text(json.dumps(dict(url=url,sha256=hashlib.sha256(b).hexdigest(),revision=rev,git_oid=spec['oid']),indent=2))
