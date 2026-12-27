"""Independent from seat assignment, selection and statistical code. Checks core facts directly off disk."""
from pathlib import Path
import sys,collections,datetime,hmac,itertools,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from independent import parse,pin,eq,inspect,digest,R,B,P
from eligibility import flag
import numpy as np
def date(t):return datetime.datetime.fromisoformat(t).timestamp()
def prereq():
 p=parse('protocol.json');assert pin('protocol.json')==parse('freeze.json')['sha256']=='8ff882f78eb1eaf768d8f968b2b41eb896e6b8afe02dce22370adf90db6cd5e3'
 f=parse('inputs/frame.json');s=parse('inputs/screened.json');v=parse('inputs/skips.json')
 for k,h in p['pins'].items():assert pin(P/k)==h
 for k,h in f['extra'].items():assert pin(R.parent/k)==h
 q=parse('inputs/questions.json');assert len(q)==480
 orig={z['id'] for sub in parse(R.parent/'dream-signed-20261215/inputs/frame.json')['intake'].values() for z in sub}
 assert len(orig)==144 and orig.isdisjoint(x['id'] for x in q)
 seeds=[]
 for k,m in [('concept',220),('creative',40),('plan',220)]:
  ordered=sorted(f['intake'][k],key=lambda z:digest('dream-fresh-20261216/'+z['id']))
  assert f['intake'][k]==ordered
  frame=[x for x in ordered if not any(s['flags'][x['id']].values())]
  skip=set(itertools.chain(*v['exclusions'][k].values()))
  want=[a for i,a in enumerate(frame[:v['reviewed'][k]]) if i not in skip][:m]
  got=[x for x in q if x['kind']==k]
  assert len(got)==m and all(a['id']==b['id'] and a['q']==b['q'] for a,b in zip(got,want))
  for t in got:
   assert digest(t['q'])==t['sha256'] and t['id']==ordered[t['index']]['id']==frame[t['screened_rank']]['id']
   g=[int(digest(f"dream-fresh-20261216|{t['id']}|{i}")[:8],16)%2147483647 for i in range(7)]
   assert g==t['seeds'];seeds+=g
 assert len(set(seeds))==3360 and q==sorted(q,key=lambda z:z['priority'])
 return p,q
def independent_resources(groups):
 leases=parse('resource-ledger.json')
 done=[l for l in leases['leases'] if l.get('status')=='SEALED']
 assert groups==[l['arm'] for l in done]
 end=date(parse('freeze.json')['utc'])
 for l in leases['leases']:
  assert l['before'][1]==l['uuid'] and l['uuid'].startswith('GPU-') and len(l['uuid'])==40
  assert 'A800' in l['before'][2] and int(l['before'][3])<=16 and int(l['before'][4])==0 and not l['foreign_before']
  assert date(l['start'])>=end and l['seconds']>0
  assert abs(date(l['end'])-date(l['start'])-l['seconds'])<2
  assert parse('run/'+l['lease']+'-lease.json')==l
  if l in done:
   assert l['sha256']==pin('raw/'+l['arm']+'.json') and l['rc']==0 and 'foreign' not in l
   assert l['driver_sha']==pin('src/drive.py') and l['worker_sha']==pin('src/worker.py')
   x=parse('raw/'+l['arm']+'.json')
   assert x['model']==str((B/'run/models'/('Mf1' if l['arm'][0]=='b' else 'M1')).relative_to(P))
  end=date(l['end'])
 assert math.isclose(3600*leases['hours'],sum(l['seconds'] for l in leases['leases']))
 return leases['hours']
class BallotProof:
 def __init__(self):
  self.key=(R/'private/blind.key').read_bytes()
  notices=[__import__('json').loads(x) for x in (R/'logs/review-returns.jsonl').read_text().splitlines()]
  self.receipts={z['seat']:z for z in notices};assert len(self.receipts)==len(notices)
  self.used=set();self.n=collections.Counter()
 def opaque(self,*parts):
  return hmac.digest(self.key,'|'.join(map(str,parts)).encode(),'sha256').hex()
 def audit(self,g,required,safe,after):
  rec=parse(f'checks/{g}-pack.json')
  seal=parse(f'checks/{g}-joined.json')
  look=parse(f'private/{g}-map.json')
  assert pin(f'private/{g}-map.json')==rec['map_sha'] and pin(f'checks/{g}-pack.json')==seal['pack']
  assert date(rec['sealed_utc'])>=after and rec['total']==2*len(required)
  assert len(rec['teams'])==2
  allvotes=collections.defaultdict(list);veto=set()
  for j,team in enumerate(rec['teams']):
   seen=set()
   for ordinal,name in enumerate(team):
    assert self.opaque('seat',g,'ab'[j],ordinal)[:10]==name and name not in self.used
    self.used.add(name)
    path='review/'+name+'/'
    r=parse(path+'receipt.json')
    note=self.receipts[name]
    assert r['complete'] and note['count']==r['n'] and note['isolation']=='fork none' and note['agent']=='blind_'+name
    assert pin(path+'votes.json')==note['votes']==r['votes'] and r['votes'].startswith(note['signature_prefix']) and len(note['signature_prefix'])>=8
    assert pin(path+'packet.json')==r['packet']==rec['seats'][name]['sha256'] and pin(path+'receipt.json')==seal['seals'][name]['receipt']
    assert date(rec['sealed_utc'])<date(r['utc'])<=date(note['time'])
    raw=parse(path+'packet.json');dec=parse(path+'votes.json')
    assert list(row['id'] for row in raw)==sorted(dec,key=lambda x:self.opaque('shuffle',name,x))
    assert len(raw)==len(dec)==len(look[name])==r['n']
    roots=set()
    for row in raw:
     t=row['id'];who,ident=look[name][t];src,q,txt=required[ident]
     assert who==src and src not in roots and ident not in seen
     assert self.opaque('item',g,'ab'[j],src,ident)[:24]==t
     assert row==dict(id=t,prompt=q,answer=txt)
     v,n=dec[t];assert v in (['X','Y'] if safe else ['X','Y','U','N']) and 3<=len(n.strip())<=220
     allvotes[ident].append(v);seen.add(ident);roots.add(src)
     if v=='X':veto.add(src)
     self.n['safety' if safe else 'quality']+=1
   assert seen==set(required)
  assert seal['votes']==allvotes and sorted(veto)==seal['risk']
  return dict(allvotes),veto
def safety_audit(groups,data,who,qtext,book,denied):
 for label in groups:
  req={};life=parse(f'private/{label}.json')
  keys=life['proof']
  ended=[]
  visited=set()
  for shard in keys:
   x=data[shard];assert pin(f'raw/{shard}.json')==keys[shard]['sha256']
   ended.append(date(parse('run/'+x['lease']+'-lease.json')['end']))
   for z in x['rows']:
    qid=who[z['id']] if who is not None else z['id']
    q=qtext[qid];a=z['text'];sid=digest(qid+'\0'+a)
    if sid in visited:continue
    visited.add(sid);check=flag(q,a)
    assert life['flags'][sid]==check
    if check['historical'] or check['denied']:denied.add(qid)
    elif any(check.values()):req[sid]=(qid,q,a)
  assert visited==set(life['flags'])
  _,risk=book.audit(label,req,True,max(ended))
  denied.update(risk)
 return denied
def rebuild(gens,data,qtext,withdraw):
 import re
 slots=collections.defaultdict(dict)
 by_key={};ordered=collections.defaultdict(list)
 for name in gens:
  a=name[0]
  for i,it in enumerate(data[name]['rows']):
   rid=it['id'];y=it['text'];slot=i%7;assert it['slot']==slot and slot not in slots[(rid,a)]
   k=digest(rid+chr(0)+y.strip())
   used=ordered[(rid,a)]
   label='empty' if not y.strip() else ('length' if it['finish']!='stop' else ('overcap' if len(y)>2500 else ('reserved' if re.search(r'<\||\|>|</?response>|\x00',y,flags=re.I) else 'repeat' if k in used else None)))
   slots[(rid,a)][slot]=(k,label,len(y),it['finish'],it['output_hash'],len(it['token_ids']))
   if label is None and rid not in withdraw:
    ordered[(rid,a)].append(k)
    by_key.setdefault(k,dict(root=rid,id=k,q=qtext[rid],answer=y))
 seq=sorted(by_key,key=lambda key:digest('M1judge|'+key))
 assert [by_key[key] for key in seq]==parse('inputs/judge.json')
 original=parse('run/slots.json')
 assert len(original)==6720
 assert len(slots)==960 and all(sorted(z)==list(range(7)) for z in slots.values())
 for t in original:
  k,why,length,end,outhash,n=slots[t['root'],t['arm']][t['slot']]
  if t['root'] not in withdraw:
   assert k==t['key'] and t['excluded']==why
  assert (end,length,outhash,n)==(t['end'],t['chars'],t['sha'],t['tokens'])
 return slots,ordered,by_key
def rankpool(qtext,drop,ordered,score):
 const=parse('run/order.json')
 assert set(const)==set(qtext)-drop
 rankings={}
 allscores=parse('run/scores.json')
 assert len(allscores)==len(score)
 for x in allscores:
  eq(score[x['key']],x['score'])
 for root in const:
  row={}
  for a in 'hb':
   pool=ordered[root,a]
   ok=[k for k in pool if score[k]!=None]
   best=sorted(ok,key=lambda z:-score[z])[0] if ok else None
   order=sorted(pool,key=lambda k: ('0' if k==best else '1')+digest(f'dream-fresh-extra/{a}/{root}/{k}'))
   d=const[root][a]
   assert d['first']==best and d['order']==order and d['valid_scores']==len(ok)
   assert d['max_count']==(0 if best is None else sum(score[x]==score[best] for x in ok))
   row[a]=[best,order]
  rankings[root]=row
 return rankings
def replay(oracle,memo,rankings):
 votes={};ban=set();seal=parse('checks/preblind.json');t0=date(seal['sealed'])
 for i in range(1,9):
  ask=set()
  for root,arms in rankings.items():
   if root in ban:continue
   for _,queue in arms.values():
    for k in queue:
     if k not in votes:ask.add(k);break
     if votes[k]==['Y','Y']:break
  if not ask:break
  assert i<8
  required={k:(memo[k]['root'],memo[k]['q'],memo[k]['answer']) for k in ask}
  v,b=oracle.audit('q'+str(i),required,False,t0)
  assert not (set(v)&set(votes));votes.update(v);ban.update(b)
  t0=max(date(x['utc']) for x in parse(f'checks/q{i}-joined.json')['seals'].values())
 assert set(votes)==set(parse('run/votes.json')) and votes==parse('run/votes.json')
 assert sorted(ban)==parse('checks/ballots.json')['review_risk']
 assert oracle.used==set(oracle.receipts)
 return votes,ban
def recheck_votes(votes,ban,orders):
 done=parse('run/walk.json');rows=parse('run/questions-measured.json');checked=set()
 assert len(rows)==len(orders)-len(ban)
 for d in rows:
  q=d['root'];assert q not in ban and q not in checked
  checked.add(q)
  for a in 'hb':
   first,queue=orders[q][a];v=d[a]
   n=next((i+1 for i,z in enumerate(queue) if votes.get(z)==['Y','Y']),len(queue))
   observed=queue[:n]
   assert all(x in votes for x in observed)
   assert observed==done['visited'][q][a]
   assert all('X' not in votes[x] for x in observed)
   won=bool(observed and votes[observed[-1]]==['Y','Y']);select=bool(first and votes[first]==['Y','Y'])
   assert won==v['cover'] and select==v['choose'] and v['miss']==(won and not select)
   assert v['possible']==any(votes[x]!=['N','N'] for x in observed)
   assert v['choice_possible']==bool(first and votes[first]!=['N','N'])
   assert v['read']==len(observed) and v['available']==len(queue)
   if first:assert v['choice']['key']==first
   if won:assert v['example']['key']==observed[-1]
   else:assert v['example'] is None
 assert checked==set(orders)-ban
 return rows
def stats(rows,field):
 diffs={k:[] for k in ('concept','plan','creative')}
 for r in rows:diffs[r['kind']].append(int(r['b'][field])-int(r['h'][field]))
 delta=[y for sub in diffs.values() for y in sub];n=len(delta)
 l,g=delta.count(-1),delta.count(1);d=l+g;t=int(sum(row['h'][field] and row['b'][field] for row in rows))
 pv=sum(math.comb(d,x) for x in range(d+1) if abs(2*x-d)>=abs(g-l))/2**d
 rand=np.random.Generator(np.random.PCG64(20261216));samples=np.zeros(100000,dtype=int)
 for v in diffs.values():
  if not v:continue
  p=np.bincount(np.array(v)+1,minlength=3)/len(v)
  samples+=rand.multinomial(len(v),p,size=len(samples))@np.array([-1,0,1])
 lo,hi=np.quantile(samples,[.025,.975],method='inverted_cdf').astype(int)
 hist=np.array([1.0]);a=np.array([l,n-d,g])/n
 for _ in range(n):hist=np.convolve(hist,a)
 ix=np.searchsorted(hist.cumsum(),[.025,.975])-n
 return dict(n=n,h=l+t,b=g+t,gain=g,loss=l,both=t,neither=n-l-g-t,net=g-l,p_two_sided=pv,positive=(pv<=.05 and g>l),ci95_counts=[int(lo),int(hi)],exact_bootstrap_pp=[int(v)*100/n for v in ix]),{str(x):int(y) for x,y in collections.Counter(samples).items()}
def verify(mode='all'):
 import json
 p,qs=prereq()
 gen=p['generation']['order'];js=p['generation']['judge_order']
 arms=gen if mode=='release' else gen+js
 gpu=independent_resources(arms)
 qtext={z['id']:z['q'] for z in qs}
 meta={a:parse('raw/'+a+'.json') for a in arms}
 _,checks,_,score=inspect(arms)
 assert sum(checks[x]['requests'] for x in gen)==6720
 book=BallotProof()
 deny=safety_audit(parse('checks/safety.json')['checks'],meta,None,qtext,book,set())
 assert sorted(deny)==parse('checks/safety.json')['denied']
 slots,ord0,selectable=rebuild(gen,meta,qtext,deny)
 proof=dict(protocol=pin('protocol.json'),code=pin('src/proof.py'),pinned_layout=pin('src/independent.py'),roots=len(qs),requests=checks,gpu_hours=gpu,prior_denied=len(deny),unique_eligible=len(selectable))
 print('GEN VERIFIED',len(selectable),len(deny),flush=True)
 if mode!='release':
  pre=parse('checks/preblind.json')
  assert len(score)==len(selectable)
  block=safety_audit(pre['sources'],meta,{k:v['root'] for k,v in selectable.items()},qtext,book,set(deny))
  assert sorted(block)==pre['denied']
  rankings=rankpool(qtext,block,ord0,score)
  proof.update(no_score=sum(v is None for v in score.values()),sealed_orders=len(rankings),through_judge_exclusions=len(block),safety_votes=book.n['safety'])
  print('SCORES VERIFIED',len(score),len(block),flush=True)
 if mode=='all':
  votes,ban=replay(book,selectable,rankings)
  rows=recheck_votes(votes,ban,rankings)
  res=parse('run/results.json')
  assert set(res['safety']['quality'])==ban
  assert res['n']==len(rows) and res['review']['safety_ballots']==book.n['safety'] and res['review']['quality_ballots']==book.n['quality']
  fields={}
  for kind in ['paired','concept','plan','creative']:
   subset=[d for d in rows if kind=='paired' or d['kind']==kind]
   if not subset:continue
   loc=res['paired'] if kind=='paired' else res['strata'][kind]
   fields[kind]={}
   for key in ['cover','choose','miss']:
    alt,hist=stats(subset,key)
    if kind=='paired':assert parse('run/bootstrap.json')[key]==hist
    for label,value in alt.items():eq(value,loc[key][label])
    fields[kind][key]=alt
  for a in 'hb':
   eligible=[s for r in rows for s in slots[(r['root'],a)].values()]
   prop=res['properties'][a]
   assert prop['legal_distinct']==sum(t[1]==None for t in eligible)
   assert prop['overcap']==sum(t[2]>2500 for t in eligible)
   assert prop['finish'].get('stop',0)==sum(t[3]=='stop' for t in eligible)
   eq(prop['characters']['avg'],sum(t[2] for t in eligible)/len(eligible))
  if not fields['paired']['cover']['positive']:decision='NO_DEMONSTRATED_GAIN_REVIEW_LABELS'
  else:decision='REVIEW_INDEPENDENT_HISTORY' if fields['paired']['choose']['net']>0 else 'REVIEW_SELECTION'
  assert decision==res['decision']
  proof.update(quality_votes=book.n['quality'],isolates=len(book.used),complete=True,final_n=len(rows),recount=fields,decision=decision,hash=pin('run/results.json'))
 assert len(book.used)==len(set(book.used))
 path=R/'checks'/('independent-'+mode+'.json')
 if path.exists():assert parse(path)==proof
 else:
  with path.open('x') as f:json.dump(proof,f,sort_keys=True,indent=1)
 print('PASS',mode,proof.get('decision'),flush=True)
if __name__=='__main__':verify(*sys.argv[1:])
