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
 if rel in ('protocol.json','freeze.json','SUMMARY.json','resource-ledger.json','verification/inventory.json','verification/opportunity.json','verification/source-limits.json'):assert read(rel)['source_sha256']==h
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
  tr=S['training']['models']['M2_pairnorm_s'+str(seed)]
  assert tr['steps']==tr['clipped_steps']==43 and tr['n_zero']==0 and tr['n_kept']==207936
  pos={row:i for i,step in enumerate(plan,1) for pair in step for row in pair}
  for x in margin_split.rows(root/'results/margins/pairs.jsonl'):
   if x['seed']==seed:
    assert pos.pop(x['row'])==x['step'] and sizes[x['row']]==[x['positive'],x['negative']]
  assert not pos
 z=grad.verify();replay.close(z,read(V/'gradient-audit.json'))
 split=margin_split.check(root,V);replay.close(split,read(V/'margin-split.json'))
 replay.close(split,S['length_objective']['fixed_terminal_split'])
 assert split['results']['all']['opposite']==0 and split['results']['all']['n']==676
 assert split['results']['all']['hypothetical_opposite']==19
 order={};edges=read(V/'order-net.json')['edge_counts']
 cache={(u['q'],u['judge'],u['left'],u['right']):u for u in replay.rows('direct')}
 panel=replay.rows('open')
 assert len(cache)==5508 and len(panel)==459
 for j,graph in edges.items():
  order[j]={}
  for key in graph:
   names=key.split('-vs-');tally={}
   for seed in (42,43):
    a,b=(replay.alias(model,seed) for model in names)
    for rec in panel:
     m=rec['models'];x=m[a][j] if b=='M1' else cache.pop((rec['qid'],j,a,b))
     raw,cap,_,_=replay.direct(x,m[a],m[b])
     if x['identical']:tag='same'
     elif not x['score_valid']:tag='missing'
     else:
      t=x['d_ab']*x['d_ba_oriented']
      tag='aligned' if t>0 else 'reversed' if t<0 else 'one_or_more_tie'
     row=tally.setdefault(tag,dict(n=0,net_raw=0,net_cap=0))
     row['n']+=1;row['net_raw']+=raw-1;row['net_cap']+=cap-1
   assert sum(v['n']for v in tally.values())==918
   order[j][key]=tally
 assert order==edges and len(order)==2 and all(len(g)==6 for g in order.values()) and not cache
 ans=replay.recompute()
old=read('verification/portable-check.json')
assert ans['inputs']==read('verification/units.json') and old['inputs']==read('verification/units-original.json')
replay.close({k:v for k,v in ans.items() if k!='inputs'},{k:v for k,v in old.items() if k!='inputs'})
for arm,values in ans['primary'].items():
 replay.close(values,S['primary'][arm]['results'])
assert S['route']==ans['route']=='STOP_M2_PAIRNORM' and S['mechanism']==ans['mechanism']
assert S['gates']['values']=={k:ans['counts']['PairNorm'][k]for k in ans['passed']}
assert S['gates']['passed']==ans['passed'] and sum(ans['passed'].values())==3
matrix={}
for judge,roles in ans['models'].items():
 matrix[judge]={}
 for label,cols in roles.items():
  for k,x in cols.items():
   for field,val in x.items():replay.close(val,S['open'][judge][label]['scores'][k][field])
  if label in edges[judge]:matrix[judge][label]=cols
assert sum(len(cols)for v in matrix.values()for cols in v.values())==48
p={a:{k:[round(t*100,2)for t in [v['point'],*v['ci975']]] for k,v in cols.items()}for a,cols in ans['primary'].items()}
assert p==dict(A2=dict(over=[-.87,-3.38,1.42],parsed=[4.75,1.67,8.00]),LenNorm=dict(over=[.87,-1.31,3.05],parsed=[-3.92,-6.75,-1.00]))
print(json.dumps(dict(status='PASS',pairs=len(sizes),steps=[43,43],masked=0,total=sum(map(sum,sizes)),primary_pp=p,by_seed=ans['by_seed'],route=ans['route'],mechanism=ans['mechanism'],counts=ans['counts']['PairNorm'],passed=ans['passed'],cells=48,direct=matrix,order_net=order,margin_split=split['results'],transition=ans['transition'],clipped=z['step_groups']['all']['clipped']),indent=2,sort_keys=True))
