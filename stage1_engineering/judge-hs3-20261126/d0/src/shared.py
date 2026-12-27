import collections,gzip,hashlib,json,os,re,tempfile,time,unicodedata
from pathlib import Path
OUT=Path(__file__).resolve().parents[1];ROOT=OUT.parents[2];ENG=ROOT/'engineering';W=ROOT/'writing/superaris/judge-rationale-data-20261126/REVIEW.md'
SEED=20261126
TIER=('not','slightly','partially','mostly','perfectly')
HEADER=re.compile(r'^The response is (not|slightly|partially|mostly|perfectly) helpful\.\s*')
LEAK=re.compile(r'@\s*response\b|\b(?:response|answer|candidate|completion|option|assistant)\s*(?:#\s*)?(?:[12ab]|one|two)\b|\b(?:better|worse|superior|inferior)\s+(?:than|to)\b|\b(?:the\s+)?(?:other|first|second|former|latter|opposing|competing|alternative)\s+(?:response|answer|candidate|completion)\b|\b(?:both|two)\s+(?:responses|answers|candidates|completions)\b|\b(?:compared (?:with|to)|unlike)\s+(?:the\s+)?(?:other|first|second|former|latter)\b',re.I)
def enc(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def sh(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for v in iter(lambda:f.read(4<<20),b''):h.update(v)
 return h.hexdigest()
def load(p):return json.loads(Path(p).read_bytes())
def save(p,x):
 p=OUT/p;p.parent.mkdir(exist_ok=True,parents=True);tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n');os.replace(tmp,p)
def prog(stage,**v):save('progress.json',dict(stage=stage,updated_unix=time.time(),gpu_hours=0,model_api_calls=0,**v))
def ranks(tag,v):return sha(f'{SEED}|{tag}|{v}'.encode())
def key(r):return sha(enc([r['context'],r['response1'],r['response2']]))
def data(k):
 with gzip.open(OUT/'sources'/k/'train.jsonl.gz','rt',encoding='utf8') as f:yield from map(json.loads,f)
def norm(s):return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
def full(hist):
 return ''.join(('' if i==0 else '<extra_id_1>'+v['role'].capitalize()+'\n')+v['content'] for i,v in enumerate(hist))
def views(hist):
 return {norm(full(hist))}|{norm(v['content']) for v in hist if v['role']=='user' and len(norm(v['content']))>=36}
def parse(s):
 m=HEADER.match(s)
 if not m:return None
 body=s[m.end():]
 return (TIER.index(m[1])+1,len(body.split()),body,m.end())
