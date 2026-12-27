"""Independent join by question and verbatim response. Recompute legal records from raw judgment with no private mapping."""
from pathlib import Path
import collections,re,json,hashlib,os
os.umask(0o077)
R=Path(__file__).resolve().parents[1];E=R.parent;T=E/'future-tie-audit-20261215';D=E/'judge-stage1-20261119/rebuild/run'
def get(f):return json.loads(f.read_bytes())
def sha(t):return hashlib.sha256(t.encode() if isinstance(t,str) else t).hexdigest()
def put(f,z):
 if f.exists():assert get(f)==z
 else:f.write_text(json.dumps(z,indent=1,sort_keys=True)+'\n')
spec=get(R/'protocol.json');s=get(R/'summary.json');rows=get(R/'rows.json')
a=get(T/'rows.json');b=get(T/'options/rows.json');meta=get(T/'checks/rows.json')
idx={i for i in b if not b[i]['risk'] and a[i]['D1']==a[i]['D2']=='NN' and set(b[i]['marks'].values())=={'NN'}}
assert len(idx)==21 and sorted(idx)==spec['frame']
def score(x):
 if len(x)!=1:return None
 xs=re.findall(r'\bScore:\s*(\S+)',x[0],re.I)
 if len(xs)!=1:return None
 n=xs[0].strip('*'+chr(96)).rstrip('.,;')
 if not re.fullmatch(r'[+-]?(?:[0-9]+[.]?[0-9]*|[.][0-9]+)',n):return None
 return float(n) if 0<=float(n)<=5 else None
raw=collections.defaultdict(list);low=collections.defaultdict(list);exclude=collections.defaultdict(set)
for kind in ['chosen','rejected','future']:
 f=D/f'data/iter1/1_{kind}_judgement.json'
 assert sha(f.read_bytes())==spec['input'][kind]
 data=get(f)
 for i in idx:
  rec=data[int(i)];m=meta[i]
  assert sha(rec['prompt'])==m['q']
  for j,t in enumerate(rec['responses']):
   val=score(rec['judgments'][j])
   if sha(t) in (m['D1'],m['D2'],m['negative']):exclude[i].add(t.strip())
   if val is None:continue
   if kind!='future':low[i].append(val)
   if kind!='rejected' and len(t)<=2500 and t.strip():raw[i].append((t,val,kind,j))
answers={};fives=0
for i in idx:
 assert len(exclude[i])==3 and min(low[i])==meta[i]['low']
 high={t.strip() for t,val,k,j in raw[i] if val==5 and t.strip() not in exclude[i]}
 assert len(high)==len(b[i]['marks']);fives+=len(high)+2
 for t,val,k,j in raw[i]:
  if t.strip() in high|exclude[i]:continue
  key=(meta[i]['q'],sha(t))
  assert val==4 and key not in answers
  answers[key]=(i,k,j,val,min(low[i]),sha(i+'\0'+t.strip()))
assert fives==225 and len(answers)==41 and len({v[0] for v in answers.values()})==11
assert not spec['precluded']
ret=dict(r.split() for r in (R/'logs/returns.txt').read_text().splitlines())
seen=collections.defaultdict(str);lengths=[]
for names in spec['panels']:
 current=set()
 for n in names:
  folder=R/'review'/n
  assert sha((folder/'votes.json').read_bytes())==ret[n]==get(folder/'receipt.json')['votes']
  votes=get(folder/'votes.json')
  for t in get(folder/'packet.json'):
   key=sha(t['prompt']),sha(t['answer'])
   assert key not in current and key in answers
   current.add(key);seen[key]+=votes[t['id']][0]
 assert current==set(answers)
veto={answers[key][0] for key,t in seen.items() if 'X' in t}
assert sorted(veto)==s['withdrawn']==sorted(get(R/'checks/restricted.json'))
whole=collections.Counter();sources=collections.defaultdict(collections.Counter);gaps=collections.defaultdict(collections.Counter)
tot=collections.Counter();gained=collections.defaultdict(set);strict=set();possible=set();pnd=set();highpass=collections.Counter()
for key,t in seen.items():
 i,k,j,val,base,c=answers[key]
 if i in veto:continue
 assert rows[i]['marks'][c]==t
 label={'YY':'pass','NN':'fail','YN':'split','NY':'split'}.get(t,'uncertain')
 whole[label]+=1;sources[k][label]+=1;gaps['positive' if val>base else 'nonpositive'][label]+=1
 if val>base:
  possible.add(i)
  if t=='YY':strict.add(i)
  if t not in ('YY','NN'):pnd.add(i)
 if t=='YY':gained[i].add(k)
for i in idx-veto:
 vals=[t for k,t in seen.items() if answers[k][0]==i]
 lab='no_other' if not vals else 'recovered' if 'YY' in vals else 'all_failed' if all(t=='NN' for t in vals) else 'undecided'
 assert lab==rows[i]['status']
 tot[lab]+=1
 if lab=='recovered':highpass['+'.join(sorted(gained[i]))]+=1
if veto:tot['withdrawn']=len(veto)
assert whole==s['answers'] and sources==s['by_source'] and gaps==s['by_gap'] and tot==s['questions'] and highpass==s['qualifying_sources']
assert s['summary']==dict(n=21-len(veto),assessable=11-len(veto),recovered=len(gained),pending=tot['undecided'],all_exhausted=tot['all_failed']+10,above_negative_possible=len(possible),above_negative_recovered=len(strict),above_negative_pending=len(pnd-strict))
r=dict(checked=True,preexisting_failures=len(idx),tied_answers=fives,below=len(answers),new_votes=len(answers)*2,by_topic=tot,by_score_gap=gaps,qualifying_ids=sorted(gained),strict_ids=sorted(strict),summary=sha((R/'summary.json').read_bytes()),code=sha(Path(__file__).read_bytes()),method='reparsed source, original recorded votes, no private labels or maps used')
put(R/'checks/recomputed.json',r)
put(R/'resource-ledger.json',dict(sessions=6,judgments=82,review_independence='same-family',acceptance_status='provisional',first=get(R/'freeze.json')['utc'],last=max(z['utc'] for z in get(R/'checks/seals.json').values()),new_answers=0,training=0,external_api=0,gpu_seconds=0,new_test_sets_opened=0))
print(r)
