import hashlib,json,sys,base64,lzma,random,tempfile,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import replay
assert __debug__ and os.environ.get('CUDA_VISIBLE_DEVICES')==''
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
S=read('SUMMARY.json');P=read('protocol.json');F=read('freeze.json')
assert P['source_sha256']==S['protocol_sha256']==F['protocol_sha256'] and F['source_sha256']==S['freeze_sha256']
assert P['development']['thresholds']==S['gates']['thresholds']
M=read('inputs/mask.json');sched=read('inputs/schedule-2.json')
sizes=list(map(json.loads,Path('inputs/lengths.jsonl').read_bytes().splitlines()))
assert len(sizes)==338 and sum(map(sum,sizes))==207936 and sum(r[0]for r in sizes)==106287
assert len({v['row']for v in M['units']})==len(M['units'])==31
n=0;key=''
for m in M['units']:
 i,a,b=[m[k]for k in ('row','start','end')]
 assert 0<a<b==sizes[i][0]-1 and m['tokens']==b-a
 n+=b-a;key+=f'{i}/{a}/{b}\n'
assert sha(key.encode())==M['sha256']=='6b1726544b71ce4af2e4cd1fcef0b4fc257a9d606fdfffd10e008ec860f987ce' and n==941
for seed in [42,43]:
 plan=sched[str(seed)];permutation=list(range(338));random.Random(seed).shuffle(permutation)
 assert len(plan)==43 and sum(sum(plan,[]),[])==permutation
 tr=S['training']['models']['M2_mask_s'+str(seed)]
 assert tr['steps']==43 and tr['n_zero']==941 and tr['absolute_masked_max']==0 and tr['mask_sha256']==M['sha256']
with tempfile.TemporaryDirectory() as tmp:
 replay.BASE=Path(tmp);replay.V=Path('verification')
 for name,h in read('verification/units.json').items():
  assert name in ['results/units/'+k+'.jsonl' for k in ['open','ifeval','gsm8k','direct']]
  buf=lzma.decompress(base64.b64decode(Path(name+'.xz.b64').read_bytes()))
  assert sha(buf)==h
  dest=replay.BASE/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(buf)
 ans=replay.recompute()
old=read("verification/portable-check.json")
assert ans["inputs"]==read("verification/units.json") and old["inputs"]==read("verification/units-original.json")
replay.close({k:v for k,v in ans.items() if k!="inputs"},{k:v for k,v in old.items() if k!="inputs"})
replay.close(ans['primary'],S['primary']['primary'])
assert S['route']==ans['route']=='STOP_M2_TAILMASK' and S['mechanism']==ans['mechanism']=='UNRESOLVED'
assert S['gates']['values']=={k:ans['counts']['Mask'][k]for k in ans['passed']}
for judge,roles in ans['models'].items():
 for label,cols in roles.items():
  for k,x in cols.items():
   for field,val in x.items():replay.close(val,S['open'][judge][label]['mean']['scores'][k][field])
v=ans['primary'];a=[round(t*100,2)for t in [v['point'],*v['ci95']]]
assert a==[-1.17,-3.83,1.5]
print(json.dumps(dict(status='PASS',pairs=len(sizes),steps=[43,43],mask_sha256=M['sha256'],masked=n,total=sum(map(sum,sizes)),primary_pp=a,route=ans['route'],mechanism=ans['mechanism'],counts=ans['counts']['Mask'],passed=ans['passed'],cells=14,mild={j:{k:v for k,v in w.items()if k in ('Mild-vs-A2','Mild-vs-C5')}for j,w in ans['models'].items()}),indent=2,sort_keys=True))
