from pathlib import Path
import sys,os,hmac,hashlib,datetime,secrets,collections,json
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src'));from select_pool import R,E,P,archive,pin,get,store,sha
C=R/'census';os.umask(0o077)
def inventory():
 fd=archive/'ours/x/pipeline_data/iter1'
 pools={k:get(fd/('1_'+t+'_judgement.json')) for k,t in [('a','rejected'),('b','chosen'),('f','future')]}
 d2=[json.loads(s) for s in (fd/'D2/train.json').read_text().splitlines() if s.strip()]
 meta=get(R/'checks/ours.json');prohibited=set(get(R/'results.json')['risk'])
 questions={};hidden={};seen=collections.Counter();codes=collections.Counter()
 for i,z in meta.items():
  if z['panel']!='secondary' or z['set']=='none' or int(i) in prohibited:continue
  src={k:p[int(i)] for k,p in pools.items()}
  assert all(len(x['responses'])==7 for x in src.values())
  q=src['a']['prompt'];assert all(x['prompt']==q for x in src.values()) and z['q']==sha(q)
  w=[a['content'] for a in d2[int(i)]['chosen'] if a['role']=='assistant'][-1]
  assert z['g']==sha(w)
  checked=all(len(s['scores'])==7 for s in src.values())
  valid=lambda t:type(t) in [float,int] and 0<=t<=5
  def sole(occ):
   if not checked:return None
   vals={src[k]['scores'][j] for k,j in occ}
   if len(vals)==1:
    value=next(iter(vals))
    if valid(value):return value
  pos=sole([(k,j) for k in 'bf' for j,t in enumerate(src[k]['responses']) if t.strip()==w.strip()])
  items={}
  for k in 'ab':
   for j,t in enumerate(src[k]['responses']):
    if not t.strip() or t.strip()==w.strip() or abs(len(t)-len(w))>100:continue
    cid=sha(i+'::'+t.strip())
    item=items.setdefault(cid,dict(index=i,source=[],reviewed=[],text_hash=sha(t),dL=len(w)-len(t),length=len(t),occurrences=[]))
    if sha(t)!=item['text_hash']:seen['whitespace']+=1
    assert sha(t)==item['text_hash'], 'whitespace-only difference requires explicit reconciliation'
    if k not in item['source']:item['source'].append(k)
    if z[k]['slot']==j:item['reviewed'].append(k)
    item['occurrences'].append([k,j])
    hidden[cid]=dict(q=q,g=w,n=t)
  for obj in items.values():
   obj['score']=sole(obj['occurrences']);seen['known' if obj['reviewed'] else 'remaining']+=1
   if len(obj['occurrences'])>1:seen['duplicates']+=len(obj['occurrences'])-1
  assert items
  questions[i]=dict(q=sha(q),chosen=sha(w),positive_score=pos,L=len(w),candidates=items)
 assert len(questions)==144 and seen['known']==203 and seen['remaining']==207
 return questions,hidden,seen
def main():
 sys.path.insert(0,str(E/'judge-self-loop-20261214/run/bin'))
 from lex import lexical
 byid,hidden,seen=inventory();print('inventory',seen)
 store(C/'checks/inventory.json',byid)
 oldhash=set(get(R/'checks/screen.json')['prior_risk_hashes'])
 for k in get(R/'results.json')['risk']:
  oldhash.update(sha(s) for s in get(R/'private/texts.json')[str(k)].values())
 screened={};bytopic={}
 for i,q in byid.items():
  for cid,rec in q['candidates'].items():
   if rec['reviewed']:continue
   z=hidden[cid];f=lexical(z['q'],z['n']);screened[cid]=f
   assert not f['denied'] and not oldhash & {sha(x) for x in z.values()}
   bytopic.setdefault(i,[]).append(cid)
 assert len(bytopic)==86 and max(map(len,bytopic.values()))==8
 store(C/'checks/screen.json',dict(flags=screened,denied=0,n=len(screened),prior_hashes=sorted(oldhash)))
 names='jade dusk pine fern lark dune iris echo mint dune2 lunar bay mars snow hill sky'.split()
 key=C/'private/key'
 if not key.exists():
  with key.open('xb') as f:f.write(secrets.token_bytes(32))
 secret=key.read_bytes();blind=lambda t:hmac.new(secret,t.encode(),hashlib.sha256).hexdigest()
 maps={s:{} for s in names};tickets={}
 for side in range(2):
  seats=names[side*8:side*8+8]
  for i in sorted(bytopic,key=lambda n:(-len(bytopic[n]),blind(str(side)+'g'+n))):
   turns=sorted(seats,key=lambda s:(len(maps[s]),blind(s+'turn'+i)))
   for s,cid in zip(turns,sorted(bytopic[i],key=lambda c:blind(str(side)+c))):
    rid=blind('id/'+s+cid)[:24];swap=side^(int(blind(cid+'pos'),16)%2)
    q=hidden[cid];maps[s][rid]=dict(index=i,id=cid,correct_slot='R' if swap else 'L',sequence=side)
    tickets[rid]=dict(id=rid,question=q['q'],left=q['n'] if swap else q['g'],right=q['g'] if swap else q['n'])
 assert len(tickets)==414
 store(C/'private/mapping.json',maps);metadata={}
 for n,seat in maps.items():
  pkt=[tickets[uid] for uid in sorted(seat,key=lambda y:blind(y+'shuffle'))];assert len(pkt)==len(set(row['question'] for row in pkt)) and len(pkt) in [25,26]
  path=C/'review'/n;path.mkdir(exist_ok=True);store(path/'packet.json',pkt)
  metadata[n]=dict(n=len(pkt),sha256=pin(path/'packet.json'));store(path/'binding.json',metadata[n])
 print({n:v['n'] for n,v in metadata.items()})
 for cid in screened:
  u=[z for s,m in maps.items() for z in m.values() if z['id']==cid]
  assert len(u)==2 and {z['correct_slot'] for z in u}=={'L','R'} and {z['sequence'] for z in u}=={0,1}
 doc=dict(state='FROZEN',packets=metadata,review='16 fresh isolated AI reviewers, same family. Each topic shown once per seat at most. Both orders per pair, identical rubric. No new ranking scores.',constraints='All remaining eligible answers without reference to old outcome. Every X excludes the entire question in the extended counts. Previously released data stay as archived.',science=pin(P/'analysis/past-matched-20261215/CENSUS.md'),pins={f:pin(R/f) for f in ['rows.json','results.json','checks/recomputed.json','protocol.json','census/src/freeze_all.py','census/checks/inventory.json','census/checks/screen.json','census/private/mapping.json','census/review/RUBRIC.md','census/src/reader.py']},qty=seen,tag='Descriptive extension, not a new validation set')
 store(C/'protocol.json',doc)
 if not (C/'freeze.json').exists():store(C/'freeze.json',dict(sha256=pin(C/'protocol.json'),utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
 print(get(C/'freeze.json'))
if __name__=='__main__':main()

