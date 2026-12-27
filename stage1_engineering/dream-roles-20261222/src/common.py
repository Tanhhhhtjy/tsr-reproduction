"""Archive metadata only. No generation, external services or model imports."""
import sys,os,hashlib,json,math,datetime,itertools
from pathlib import Path
from collections import Counter,defaultdict
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def get(p):return load(R/p)
def relative(p):return str(p.relative_to(P))
def save(f,x):
 p=R/f
 assert p.resolve().is_relative_to(R)
 s=json.dumps(x,sort_keys=True,indent=1,ensure_ascii=False,allow_nan=False)+'\n'
 if p.exists():assert p.read_bytes()==s.encode(),p
 else:
  with p.open("x")as w:w.write(s)
 return sha(p)
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def pin(p,checksum):
 assert p.resolve().is_relative_to(P) and sha(p)==checksum,relative(p)
 records[relative(p)]=checksum
records={}
deps={
 'disagreement-20261216':'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26',
 'query-20261222':'ed8aec6fd34c1ffd91f7154177b601eb90d47a89b4b45df5917486cbbd779825',
 'bridge-20261221':'ef6d3f17f1651c55ac807b175703b5823278a1a392018566fd18c9f202ecaccf',
 'supply-20261216':'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108',
 'opportunity-20261216':'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3',
 'ties-20261221':'eaa935b24324ffb58818279f00252965bcf0afd8f52e4122f8703a38642fc060'
}
memo={}
def old(tag,fn):
 t=next(t for t in deps if t.startswith(tag+'-'))
 d=E/('dream-'+t);pack=d/'SHA256SUMS';p=d/fn
 assert p.resolve().is_relative_to(d) and p.suffix=='.json'
 if t not in memo:
  pin(pack,deps[t]);memo[t]={str(Path(l[66:])):l[:64]for l in pack.read_text().splitlines()}
 pin(p,memo[t][fn])
 return load(p)
def grade(x):
 assert isinstance(x,str) and len(x)==2 and not set(x)-set('YNU')
 return {'YY':'Y','NN':'N'}.get(x,'U')
def ref(k):return sha(A/k)
def choices():
 return ['B_R','HB_R','5_R','5_lower','5_any','unrestricted']
def edges():
 return ['B_R','H_R','HB_R','HB_peer','R_HB','trio_keep','trio','5_R','5_lower','5_any','unrestricted','actual_origin','allow_tied','allow_new_neg','5_R_H','5_R_B','5_lower_H','5_any_H','unrestricted_H','5_R_B_source_priority']

