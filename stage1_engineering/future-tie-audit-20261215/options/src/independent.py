"""Second reconstruction using source triples, raw judgments and protected text identities only."""
from pathlib import Path
import os,sys,json,hashlib,re,collections,fractions,math
O=Path(__file__).resolve().parents[1];R=O.parent;D=R.parent/'judge-stage1-20261119/rebuild/run'
os.umask(0o077)
def h(t):return hashlib.sha256(t.encode() if isinstance(t,str) else t).hexdigest()
def g(f):return json.loads(f.read_bytes())
def put(f,x):
 if f.exists():assert g(f)==x
 else:f.write_text(json.dumps(x,indent=1,sort_keys=True,ensure_ascii=False)+'\n')
def which():
 m=g(R/'protocol.json');nn={i for i,v in g(R/'rows.json').items() if v['D1']==v['D2']=='NN'}
 assert len(nn)==35
 before=g(R/'checks/rows.json');qs={before[i]['q']:i for i in nn}
 # Reconstruct all eligible exact fives in the original D1/D2 input pairs, never using private/maps.
 banned=collections.defaultdict(set)
 for sub in ('iter1/D1','iter1_future_tie_charcap_distinct/D2'):
  path=D/'data'/sub/'train.json';assert h(path.read_bytes())==m['bindings'][str(path.relative_to(R.parents[1]))]
  for line in path.read_text().splitlines():
   z=json.loads(line);k=h(z['prompt'])
   if k not in qs:continue
   t=before[qs[k]];a=z['chosen'][-1]['content'];n=z['rejected'][-1]['content']
   if h(n)==t['negative'] and h(a)==t['D1' if sub.endswith('D1') else 'D2']:banned[qs[k]].update((a.strip(),n.strip()))
 assert len(banned)==35 and all(len(x)==3 for x in banned.values())
 by=collections.defaultdict(lambda:collections.defaultdict(list));order={}
 for s in ('chosen','future'):
  f=D/f'data/iter1/1_{s}_judgement.json'
  assert h(f.read_bytes())==m['bindings'][str(f.relative_to(R.parents[1]))]
  tab=g(f)
  for i in nn:
   z=tab[int(i)];assert h(z['prompt'])==before[i]['q']
   for pos,ans in enumerate(z['responses']):
    if len(ans)>2500 or not ans.strip() or ans.strip() in banned[i]:continue
    q=z['judgments'][pos]
    if len(q)!=1:continue
    marks=re.findall(r'(?i)\bscore:\s*(\S+)',q[0])
    if len(marks)!=1:continue
    s0=marks[0].strip(chr(96)+'*').rstrip('.,;')
    if not re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)',s0) or float(s0)!=5:continue
    key=i,h(ans.strip())
    by[key][s].append(pos);order.setdefault(key,(h(ans),h(i+'\0'+ans.strip())))
 assert len(order)==329
 assert {c:dict(idx=i,sha256=raw,slots=by[i,w]) for (i,w),(raw,c) in order.items()}==g(O/'checks/slots.json')
 return {(before[i]['q'],raw):(i,c,sorted(by[i,w])) for (i,w),(raw,c) in order.items()}
def verify():
 lookup=which();spec=g(O/'protocol.json')
 packets=[{},{}]
 for j,panel in enumerate(spec['teams']):
  for k in panel:
   f=O/'review'/k
   assert h((f/'packet.json').read_bytes())==spec['packets'][k]['sha256']
   for x in g(f/'packet.json'):
    t=(h(x['prompt']),h(x['answer']))
    assert t in lookup and t not in packets[j]
    packets[j][t]=(k,x['id'])
  assert set(packets[j])==set(lookup)
 put(O/'checks/packet-verification.json',dict(questions=len({v[0] for v in lookup.values()}),unique_per_round=len(lookup),rounds=2,verify_program=h(Path(__file__).read_bytes()),rejoined_without_private_map=True))
 if '--input-only' in sys.argv:print('both panels match ordered raw eligible candidates, 329 per panel');return
 returns=dict(row.split() for row in (O/'logs/returns.txt').read_text().splitlines() if row.strip());assert len(returns)==12
 ballots={}
 for name,signature in returns.items():
  loc=O/'review'/name
  assert h((loc/'votes.json').read_bytes())==signature==g(loc/'receipt.json')['votes']
  ballots[name]=g(loc/'votes.json')
 result=g(O/'results.json');rows=g(O/'rows.json')
 joined=collections.defaultdict(dict);info=collections.defaultdict(dict)
 for key,(i,c,sides) in lookup.items():
  tag=''.join(ballots[d[key][0]][d[key][1]][0] for d in packets)
  joined[i][c]=tag;info[i][c]=sides
 assert {k:r['marks'] for k,r in rows.items()}==joined
 risk={i for i,b in joined.items() if any('X' in t for t in b.values())}
 assert result['withdrawn']==sorted(risk)==sorted(g(O/'checks/restricted.json'))
 grp=collections.Counter();src=collections.Counter();ballots=collections.Counter();by=collections.defaultdict(collections.Counter)
 uniform=fractions.Fraction(0,1);at_least_one=set();ids=set(joined)-risk
 for i in sorted(ids):
  labels=joined[i];accepted={c for c,s in labels.items() if s=='YY'}
  tag='multiple' if len(accepted)>1 else 'one' if accepted else 'all_N' if set(labels.values())=={'NN'} else 'uncertain'
  assert rows[i]['group']==tag
  grp[tag]+=1
  if accepted:at_least_one.add(i)
  uniform+=fractions.Fraction(len(accepted),len(labels)+2)
  src['+'.join(sorted({n for c in accepted for n in info[i][c]})) or 'none']+=1
  for c,x in labels.items():
   split={'NN':'N','YY':'Y','NY':'S','YN':'S'}.get(x,'U')
   ballots[split]+=1
   for n in info[i][c]:by[n][split]+=1
 assert result['source_answers']==by and result['source_coverage']==src
 assert result['topics']==grp and result['verdicts']==ballots
 assert len(at_least_one)==result['any_good'] and len(ids)==result['kept'] and sum(ballots.values())==result['retained_candidates']
 assert math.isclose(float(uniform),result['uniform_expected'],abs_tol=1e-12)
 verify=dict(passed=True,code=h(Path(__file__).read_bytes()),answers=329,judgments=658,safe_topics=len(ids),confirmed_topics=sorted(at_least_one),confirmed_total=len(at_least_one),uniform_fraction=str(uniform),categories=grp,reconstructed_sources=src,summary=h((O/'results.json').read_bytes()))
 put(O/'checks/recomputed.json',verify)
 print(verify)
if __name__=='__main__':verify()
