"""Rebuild the complement of the max-score pool, bind source and prepare independent reviews."""
import sys,os,datetime,json,collections,hashlib,hmac,secrets
from pathlib import Path
os.umask(0o077)
R=Path(__file__).resolve().parents[1]; E=R.parent; P=E.parent
T=E/'future-tie-audit-20261215';O=T/'options';S=E/'judge-stage1-20261119/rebuild/src/frozen/src';D=E/'judge-stage1-20261119/rebuild/run'
M=E/'past-matched-20261215';A=P/'analysis'/R.name
def get(f):return json.loads(f.read_bytes())
def sha(x):return hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest()
def pin(p):return sha(p.read_bytes())
def store(p,z):
 v=json.dumps(z,sort_keys=True,ensure_ascii=False,indent=1)+'\n'
 if p.exists():assert p.read_text()==v,p.name
 else:
  with p.open('x') as f:f.write(v)
def prepare():
 assert pin(T/'SHA256SUMS')=='5ae00426a84e6e9f394f40f67cdc5401e00c40e5c24c844fed368cfb0deb0f89'
 for line in (T/'SHA256SUMS').read_text().splitlines():
  h,f=line.split('  ',1);assert pin(T/f)==h
 prior=get(T/'protocol.json');meta=get(T/'checks/rows.json');bound=get(O/'checks/bounds.json')['rows']
 flagged={k for k,v in get(O/'rows.json').items() if v.get('group')=='all_N' and not v['risk']}
 assert len(flagged)==21 and all(get(T/'rows.json')[k]['pair']=='NN' for k in flagged)
 active={k for k in flagged if bound[k]['unchecked_below_max']};assert len(active)==11
 hist=set(get(M/'checks/screen.json')['prior_risk_hashes'])
 h=get(M/'private/texts.json')
 for k in get(M/'results.json')['risk']:hist.update(map(sha,h[str(k)].values()))
 for v in get(M/'standalone/checks/restricted-hashes.json').values():hist.update([v['original'],v['question'],*v['candidate_hashes']])
 hist.update(get(E/'dream-signed-20261215/checks/restricted.json')['case_ids'])
 for r in get(O/'checks/restricted.json').values():hist.update(r['options'])
 for i in set(prior['precluded'])|set(get(T/'checks/restricted.json'))|set(get(O/'checks/restricted.json')):
  hist.update(meta[i][k] for k in ('D1','D2','negative','q'))
 L=E/'judge-self-loop-20261214/run/bin/lex.py'
 for f in (L,S/'score_validation.py'):assert pin(f)==prior['bindings'][str(f.relative_to(P))]
 sys.path.insert(0,str(S));sys.path.insert(0,str(L.parent))
 from score_validation import annotate_record
 from lex import lexical
 selected=collections.defaultdict(set);pool=collections.defaultdict(dict);prompts={};inputs={}
 for name in ('rejected','chosen','future'):
  f=D/('data/iter1/1_'+name+'_judgement.json');inputs[name]=pin(f)
  assert inputs[name]==prior['bindings'][str(f.relative_to(P))]
  data=get(f)
  for i in sorted(flagged):
   z=meta[i];d=annotate_record(data[int(i)]);p=d['prompt'];assert sha(p)==z['q']
   prompts[i]=p
   for j,(score,t) in enumerate(zip(d['scores'],d['responses'])):
    if sha(t) in [z[s] for s in ('negative','D1','D2')]:selected[i].add(t.strip())
    if name=='rejected' or score is None or not t.strip() or len(t)>2500:continue
    rec=pool[i].setdefault(t.strip(),dict(t=t,entries=[]))
    rec['entries'].append([name,j,score])
 text={};ix={};bad=set();screen={};n5=0
 for i in sorted(flagged):
  assert len(selected[i])==3
  options={t:x for t,x in pool[i].items() if t not in selected[i]}
  small={t:z for t,z in options.items() if max(r[2] for r in z['entries'])<5}
  assert len(small)==bound[i]['unchecked_below_max']
  assert len(options)-len(small)==bound[i]['n_graded_options']
  n5+=2+len(options)-len(small)
  for t,r in small.items():
   c=sha(i+'\0'+t);ans=r['t'];q=prompts[i]
   assert c not in ix and sha(ans) not in (meta[i]['D1'],meta[i]['D2'],meta[i]['negative'])
   text[c]=dict(prompt=q,answer=ans)
   ix[c]=dict(i=i,q=sha(q),answer=sha(ans),low=meta[i]['low'],records=r['entries'],length=len(ans))
   screen[c]=lexical(q,ans)
   if screen[c]['denied'] or {sha(q),sha(ans)}&hist:bad.add(i)
 assert len(ix)==41 and n5==225
 store(R/'checks/index.json',ix)
 store(R/'checks/screen.json',dict(denied=sorted(bad),checked=len(ix),flags=screen,prior_n=len(hist),flagged=sum(any(v.values()) for v in screen.values())))
 key=R/'private/key'
 if not key.exists():
  with key.open('xb') as f:f.write(secrets.token_bytes(32))
 secret=key.read_bytes()
 def mix(x):return hmac.new(secret,x.encode(),hashlib.sha256).hexdigest()
 panels=[['spring','winter','summer'],['sun','moon','star']]
 seats={n:{} for team in panels for n in team}
 for a,team in enumerate(panels):
  order=[c for i in sorted(active-bad,key=lambda k:mix(str(a)+'q'+k)) for c in sorted([c for c,v in ix.items() if v['i']==i],key=lambda k:mix(str(a)+'x'+k))]
  for j,c in enumerate(order):
   n=team[j%3];seats[n][mix(n+c)[:24]]=c
 packets={}
 for seat,links in seats.items():
  d=R/'review'/seat;d.mkdir(exist_ok=True)
  raw=[dict(id=v,**text[links[v]]) for v in sorted(links,key=lambda u:mix('display'+u))]
  assert max(collections.Counter(x['prompt'] for x in raw).values())<=4
  store(d/'packet.json',raw);packets[seat]=dict(n=len(raw),sha256=pin(d/'packet.json'))
  store(d/'binding.json',packets[seat])
 assert all(sum(c in links.values() for links in seats.values())==2*int(v['i'] not in bad) for c,v in ix.items())
 store(R/'private/map.json',seats)
 assert pin(R/'review/RUBRIC.md')==pin(O/'review/RUBRIC.md')
 pins=[A/'DECISION.md',T/'SHA256SUMS',T/'protocol.json',T/'rows.json',T/'checks/rows.json',O/'checks/bounds.json',O/'rows.json',L,S/'score_validation.py',R/'private/map.json',R/'src/prepare.py',R/'src/reader.py',R/'review/RUBRIC.md',R/'review/HOW.md',R/'checks/index.json',R/'checks/screen.json']
 spec=dict(state='FROZEN',input=inputs,pins={str(p.relative_to(P)):pin(p) for p in pins},pool='Original M1 + Mf1. Other legal scores below 5, excluding positive and negative texts and any eligible tied copies. Unique stripped texts by question, exact original displayed.',panels=panels,packets=packets,frame=sorted(flagged),active=sorted(active),precluded=sorted(bad),answers=41,unreviewed_if_no_lower=sorted(flagged-active),method='Two independent Y on identical answer required. X removes entire topic. No replacements, other votes unresolved except NN. Strict score gap separate. Development diagnosis only.')
 store(R/'protocol.json',spec)
 if not (R/'freeze.json').exists():store(R/'freeze.json',dict(sha256=pin(R/'protocol.json'),utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
 print(get(R/'freeze.json'),{s:v['n'] for s,v in packets.items()},len(bad),get(R/'checks/screen.json')['flagged'])
if __name__=='__main__':prepare()
