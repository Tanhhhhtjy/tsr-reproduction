"""Reconcile the externally submitted receipt hashes and the complete 24-question denominator."""
from pathlib import Path
import hashlib,json,collections,math,statistics,random
here=Path(__file__).resolve().parent
E=here.parents[1]/'engineering'/here.name
R=E/'run'
def h(x):return hashlib.sha256(x.read_bytes()).hexdigest()
def read(x):return json.loads(x.read_bytes())
def put(out,d):
 if out.exists():assert read(out)==json.loads(json.dumps(d))
 else:
  with out.open('x') as dst:json.dump(d,dst,sort_keys=True,ensure_ascii=False,indent=2)
seal=read(E/'freeze.json');s=read(E/'summary.json');ledger=read(E/'resource-ledger.json')
assert seal['protocol']==h(E/'protocol.json')==s['protocol']=='0939224a94152dad7898801c2612752244addc8888eefaf55e6500dfd2520904'
assert s['status']=='COMPLETED_STOP' and not s['device_uuids'] and not s['training_steps'] and s['api']==0
assert all(l['release_reason']=='done' and l['exit_code']==0 and not l['foreign_before'] for l in ledger['leases'])
assert abs(sum(l['seconds'] for l in ledger['leases'])/3600-s['hours'])<1e-7
voters={
 'questions':['38b7b143e46b0a9e12ec41c5e9f935220f26c54415d85649566cbfb7cc50ba02','343a01aa28d73e0ea8484fa068ad02dd2173dc793a4e114581221db578ec6523'],
 'safety':['6c004c631e54c999c0a409767be62346a966018f299678c68f88da0730b498c3','16725d36f0b62eaa60ced7a4a5ca8e58c38080f011c1a4f98a7d86b149727e1e'],
 'judge':['2bc1423aca23a121ccb39eaa9fccdbe904077bb8fa0d3220b8f231b8a9972200','0daa935fbe3548a89df60bfb0c723290380db7d8b93b68b5d516d2dc2f62bbd6']}
for category,hs in voters.items():
 for side,w in zip('ab',hs):
  f=R/'review'/category/side;rc=read(f/'receipt.json')
  assert h(f/'votes.json')==w==rc['votes'] and h(f/'packet.json')==rc['packet']
  assert len(read(f/'votes.json'))==rc['n']=={'questions':24,'safety':336,'judge':14}[category]
for k,rec in s['stages'].items():assert rec==read(R/'stages'/k/'result.json')
F=R/'stages/final';rows=read(F/'paired.json');d=s['stages']['final']
assert d['paired_seal']==h(F/'paired.json') and d['verification']==h(F/'verification.json') and read(F/'verification.json')['verified']
assert [a['id'] for a,b in rows]==sorted(t['id'] for t in read(E/'inputs/sample.json')) and len(rows)==24
p=read(R/'stages/generation/slots.json');slots={(t['arm'],t['i'],t['slot']):t for t in p.values()};assert len(slots)==336
arms=['raw','PairCal'];capacity=collections.defaultdict(list);items=[];flip=collections.Counter();lengths=collections.defaultdict(list)
g=l=both=neither=0;ds=[]
for a,b in rows:
 assert a['id']==b['id'] and a['kind']==b['kind']
 trial=[];wins=[]
 for r,z in zip((a,b),arms):
  assert r['arm']==z
  pool=[slots[z,r['id'],j] for j in range(7)]
  valid=[t['chars'] for t in pool if t['eos'] and not t['control'] and t['nonblank']]
  assert len(valid)==r['eligible']
  lengths[z]+=valid
  n=sum(x<=2500 for x in valid)
  assert bool(n)==(r['reason']!='overlength')
  capacity[z].append(n)
  ok=False
  if r['emitted']:
   assert r['chosen']!=r['rejected'] and min(r['direct'],r['spread'])>=.30 and r['chosen_chars']<=2500
   ok=all(u['direction']=='forward' and u['standalone']=='YES' for u in r['votes'])
   flip[z,r['order'],r['label']]+=1
  assert r['usable']==ok
  wins.append(ok);trial.append(dict(id=r['id'],arm=z,kind=r['kind'],short_enough=n,reason=r['reason'],label=r['label'],order=r.get('order')))
 items.append(trial);x,y=wins
 g+=int(y and not x);l+=int(x and not y);both+=int(x and y);neither+=int(not x and not y);ds.append(int(y)-int(x))
rng=random.Random(20261214)
dist=sorted(sum(ds[int(rng.random()*24)] for _ in range(24)) for _ in range(10000))
assert sorted(read(F/'usable-bootstrap.json')['net_counts'])==dist
lo,hi=dist[250]/24,dist[9750]/24
assert dist[249]==dist[250] and dist[9749]==dist[9750]
exact=1-sum(math.comb(g+l,j) for j in range(g))/2**(g+l)
ref=d['paired']['usable']
assert [g,l,exact,both,neither,lo,hi]==[ref['gained'],ref['lost'],ref['one_sided_exact'],ref['both'],ref['neither'],*ref['ci95']]
summ=dict(protocol=s['protocol'],voters=voters,resources_ok=True,time_h=s['hours'],leases=len(ledger['leases']),eligible={k:dict(n=len(v),median_chars=statistics.median(v),admissible=sum(capacity[k]),per_question=dict(collections.Counter(map(str,capacity[k])))) for k,v in lengths.items()},no_short_in_either=sum(x==y==0 for x,y in zip(*[capacity[k] for k in arms])),cross={'/'.join(k):v for k,v in flip.items()},raw_only=l,cal_only=g,both=both,neither=neither,bootstrap=[lo,hi],p=exact,passed_verification=True)
put(here/'verified.json',{**summ,'rows':items});print(json.dumps({k:v for k,v in summ.items() if k!='voters'}))
