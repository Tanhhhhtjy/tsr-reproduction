"""Rebuild the paired outcomes, terminal algebra and order diagnostics on CPU."""
import hashlib,json,sys,base64,lzma,random,tempfile,os,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import replay,gradient_audit as grad,margin_split
assert __debug__ and os.environ.get('CUDA_VISIBLE_DEVICES')==''
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
S=read('SUMMARY.json');P=read('protocol.json');F=read('freeze.json')
assert P['source_sha256']==S['protocol_sha256']==F['protocol_sha256'] and F['source_sha256']==S['freeze_sha256']
assert P['development']['thresholds']==S['gates']['thresholds']
for rel,h in read('source-hashes.json')['inputs'].items():
 if rel in ('protocol.json','freeze.json','SUMMARY.json','resource-ledger.json'):assert read(rel)['source_sha256']==h
 elif rel=='verification/units.json':assert sha(Path('verification/units-original.json').read_bytes())==h
 elif rel.startswith('verification/') or rel=='inputs/schedule-2.json':assert sha(Path(rel).read_bytes())==h
sched=read('inputs/schedule-2.json')
sizes=list(map(json.loads,Path('inputs/lengths.jsonl').read_bytes().splitlines()))
assert len(sizes)==338 and sum(map(sum,sizes))==207936 and sum(r[0]for r in sizes)==106287
assert sum(a>b for a,b in sizes)==228 and sum(307.598/n>2 for row in sizes for n in row)==63
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp);V=Path('verification').resolve()
 replay.BASE=grad.D=root;replay.V=grad.V=V
 for group,names,pins in [('units',['open','ifeval','gsm8k','direct'],read(V/'units.json')),('margins',['responses','steps','pairs'],read(V/'margins.json')['data'])]:
  assert sorted(pins)==sorted('results/'+group+'/'+k+'.jsonl' for k in names)
  for name,h in pins.items():
   buf=lzma.decompress(base64.b64decode(Path(name+'.xz.b64').read_bytes()))
   assert sha(buf)==h
   dest=root/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(buf)
 for seed in (42,43):
  plan=sched[str(seed)];permutation=list(range(338));random.Random(seed).shuffle(permutation)
  assert len(plan)==43 and sum(sum(plan,[]),[])==permutation
  tr=S['training']['models']['M2_lennorm_s'+str(seed)]
  assert tr['steps']==tr['clipped_steps']==43 and tr['n_zero']==0 and tr['n_kept']==207936
  pos={row:i for i,step in enumerate(plan,1) for pair in step for row in pair}
  for x in margin_split.rows(root/'results/margins/pairs.jsonl'):
   if x['seed']==seed:
    assert pos.pop(x['row'])==x['step'] and sizes[x['row']]==[x['positive'],x['negative']]
  assert not pos
 z=grad.verify();replay.close(z,read(V/'gradient-audit.json'))
 split=margin_split.check(root,V);replay.close(split,read(V/'margin-split.json'))
 replay.close(split,S['length_objective']['fixed_terminal_split'])
 assert split['results']['all']['opposite']==22
 order={}
 for x in replay.rows('direct'):
  k='same' if x['identical'] else 'aligned' if x['d_ab']*x['d_ba_oriented']>0 else 'reversed'
  row=order.setdefault(x['judge'],{}).setdefault(k,dict(n=0,net_raw=0,net_cap=0))
  row['n']+=1;row['net_raw']+=x['raw'];row['net_cap']+=x['cap']
 assert order==read(V/'order-net.json')['judges']
 ans=replay.recompute()
old=read('verification/portable-check.json')
assert ans['inputs']==read('verification/units.json') and old['inputs']==read('verification/units-original.json')
replay.close({k:v for k,v in ans.items() if k!='inputs'},{k:v for k,v in old.items() if k!='inputs'})
replay.close(ans['primary'],S['primary']['results'])
assert S['route']==ans['route']=='STOP_M2_LENNORM' and S['mechanism']==ans['mechanism']==dict(over='UNRESOLVED',parsed='IMPROVED')
assert S['gates']['values']=={k:ans['counts']['LenNorm'][k]for k in ans['passed']}
for judge,roles in ans['models'].items():
 for label,cols in roles.items():
  for k,x in cols.items():
   for field,val in x.items():replay.close(val,S['open'][judge][label]['scores'][k][field])
p={k:[round(t*100,2)for t in [v['point'],*v['ci975']]] for k,v in ans['primary'].items()}
assert p==dict(over=[-1.74,-4.36,.87],parsed=[8.67,5.67,11.75])
print(json.dumps(dict(status='PASS',pairs=len(sizes),steps=[43,43],masked=0,total=sum(map(sum,sizes)),primary_pp=p,route=ans['route'],mechanism=ans['mechanism'],counts=ans['counts']['LenNorm'],passed=ans['passed'],cells=sum(map(len,ans['models'].values())),direct={j:w['LenNorm-vs-A2']for j,w in ans['models'].items()},order_net=order,margin_split=split['results'],transition=ans['transition'],clipped=z['step_groups']['all']['clipped']),indent=2,sort_keys=True))
