"""Bind archive-only, risk-cleared, anonymous reverse-order pairs. Before new ballots."""
import sys,os,hmac,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
os.umask(0o077)
G=E/'dream-supply-20261216';J=T
old=read(J/'private/initial.json');mark=read(J/'rows.json');s=read(G/'rows.json');decision=P/'analysis'/R.name/'DECISION.md'
assert hfile(G/'SHA256SUMS')=='0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108'
assert hfile(J/'SHA256SUMS')=='9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26'
assert len(s)==140 and set(s)==(set(mark)&set(read(G/'protocol.json')['ids']))-set(read(G/'checks/withdrawn.json'))
assert read(G/'checks/opportunity-check.json')['verified'] and read(G/'checks/independent.json')['ok']
assert hfile(R/'review/RUBRIC.md')==hfile(E/'past-matched-20261215/review/RUBRIC.md')
assert hfile(R/'src/reader.py')==hfile(E/'past-matched-20261215/src/reader.py')
deny=set(read(J/'private/deny.json'));md=read(J/'checks/intake.json')
orig=read(J/'checks/origins.json')
paths=[G/'rows.json',G/'checks/withdrawn.json',G/'checks/opportunity-by-topic.json',J/'private/deny.json',J/'private/initial.json',J/'checks/safe.json',J/'checks/intake.json',J/'rows.json',R/'review/RUBRIC.md',decision,R/'src/reader.py',R/'src/freeze.py',R/'src/common_d.py',R/'src/paired.py',J/'SHA256SUMS',G/'SHA256SUMS']
m0={}
for src,label in [('H','chosen'),('B','future')]:
 path=B/'run/data/iter1'/('1_'+label+'_judgement.json')
 assert hfile(path)==orig[str(path.relative_to(P))];paths.append(path)
 rr=read(path);m0[src]={i:rr[int(i)] for i in s};del rr
rows={};data={};stats=collections.Counter();review=read(G/'checks/opportunity-by-topic.json')
for i,row in s.items():
 q=old[i]['q']; assert digest(q)==mark[i]['q']==md[i]['q']
 assert all(m0[a][i]['prompt']==q for a in 'BH')
 t={a:old[i][a] for a in 'BHR' if a in old[i]}
 v=mark[i]['votes']; assert all(v.get(a) and 'X' not in v[a] for a in t)
 if 'R' in t:assert digest(t['R'])==md[i]['R_locked']
 seen=set();opts=[];meta={}
 for h,a in enumerate('BH'):
  for rec in row[a]:
   if rec['reason']!='eligible' or rec['score']!=5:continue
   ans=m0[a][i]['responses'][rec['slot']]
   assert digest(ans)==rec['answer'] and 'X' not in rec['votes']
   if ans==t[a]:seen.add(a)
   if rec['votes']=='YY':opts.append((abs(len(ans)-len(t['B'])),h,rec['slot'],ans,a))
 assert seen==set('BH')
 if v['B']!='YY' and opts:
  d,_,slot,t['A'],a=min(opts)
  assert i in review and d==review[i]['nearest_gap'] and t['A'].strip()!=t['B'].strip()
  meta=dict(source=a,slot=slot,delta=len(t['A'])-len(t['B']))
 assert ('A' in t)==(i in review)
 for x in t.values():
  assert x.strip() and digest(x) not in deny and digest(q) not in deny and not any(k in x for k in ['<|','|>','<<<','>>>','\0'])
  r=scan(q,x);assert not r['denied'] and not r['historical']
 keys={};labels={};d={}
 for label in ('BH','BR','HR','AB','AR'):
  a,b=label
  if a not in t or b not in t:continue
  assert t[a].strip()!=t[b].strip()
  h1,h2=digest(t[a]),digest(t[b]);key=digest(min(h1,h2)+max(h1,h2))
  if key not in keys:
   keys[key]=len(d);d[len(d)]=(t[a],t[b])
  k=keys[key];labels[label]=dict(pair=k,reverse=(t[a]!=d[k][0]))
  stats[label]+=1
 rows[i]=dict(q=digest(q),tags={a:digest(x) for a,x in t.items()},L={a:len(x) for a,x in t.items()},vv={a:v[a] for a in t if a!='A'},meta=meta,labels=labels)
 data[i]=d
assert dict(stats)==dict(BH=140,BR=139,HR=139,AB=41,AR=40)
assert len(set(v['q'] for v in rows.values()))==len(rows)
write(R/'private/links.json',rows)
kf=R/'private/panels.key'
if not kf.is_file():
 with kf.open('xb') as f:f.write(os.urandom(32))
key=kf.read_bytes()
def tag(*xs):return hmac.new(key,'|'.join(map(str,xs)).encode(),hashlib.sha256).hexdigest()
teams=[[label+str(i+1).zfill(2) for i in range(10)] for label in 'uv'];bags={};ids=set();seats={}
for arm,side in enumerate(teams):
 out={z:{} for z in side}
 for i,d in sorted(data.items(),key=lambda r:tag('q',arm,r[0])):
  order=sorted(side,key=lambda z:(len(out[z]),tag('seat',z,i)))
  assert len(order)>=len(d)
  for z,j in zip(order,sorted(d,key=lambda x:tag('pair',arm,i,x))):
   b=(int(tag('mirror',i,j),16)+arm)%2
   x=tag('opaque',z,i,j)[:22];assert x not in ids;ids.add(x);out[z][x]=(i,j,b)
 for z,m in out.items():
  bags[z]={x:list(v) for x,v in m.items()};p=R/'review'/z
  arr=[]
  for x in sorted(m,key=lambda x:tag('order',z,x)):
   i,j,b=m[x];a=data[i][j]
   arr.append(dict(id=x,question=old[i]['q'],left=a[b],right=a[1-b]))
  assert len({r['question'] for r in arr})==len(arr)
  write(p/'packet.json',arr);seats[z]=dict(n=len(arr),sha256=hfile(p/'packet.json'))
  write(p/'binding.json',seats[z])
tot=sum(map(len,data.values()))
assert len(ids)==2*tot
write(R/'private/map.json',bags)
paths.extend([R/'private/map.json',R/'private/links.json'])
cfg=dict(state='FROZEN',unit='one question',pins={str(p.relative_to(P)):hfile(p) for p in paths},precommit=str(decision.relative_to(P)),counts=stats,topics=len(data),pairs=tot,total=len(ids),seats=seats,teams=teams,seed_binding=digest(key),review_independence='isolated same-family sessions',acceptance_status='provisional',api=0,training=0,gpu_seconds=0)
write(R/'protocol.json',cfg)
if not (R/'freeze.json').exists():write(R/'freeze.json',dict(at=utc(),sha256=hfile(R/'protocol.json')))
assert read(R/'freeze.json')['sha256']==hfile(R/'protocol.json')
print(read(R/'freeze.json'),tot,len(ids),[v['n'] for v in seats.values()])
