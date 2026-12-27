"""Do not rely on the opportunity summary or the derived group decisions."""
from pathlib import Path
import hashlib,sys,itertools,collections,json,math
assert sys.flags.isolated and __debug__
root=Path(__file__).resolve().parents[1]
O=root.parent/'dream-opportunity-20261216'
D=root.parent/'dream-disagreement-20261216'
def h(x):return hashlib.sha256(x if isinstance(x,bytes) else x.encode()).hexdigest()
def get(root,f,t=None):
 data=(root/f).read_bytes()
 if t:assert h(data)==t
 return json.loads(data)
def inventory(d,t):
 by=(d/'SHA256SUMS').read_bytes(); assert h(by)==t
 return {str(Path(line[66:])):line[:64] for line in by.decode().splitlines()}
ot=inventory(O,'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3')
dt=inventory(D,'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26')
pairs=get(D,'private/initial.json',dt['private/initial.json'])
single=get(D,'rows.json',dt['rows.json'])
protocol=get(O,'protocol.json',ot['protocol.json'])
assert h((O/'logs/returns.txt').read_bytes())==ot['logs/returns.txt']
signed=dict(s.split() for s in (O/'logs/returns.txt').read_text().splitlines())
assert len(set(sum(protocol['teams'],[])))==20==len(signed)
raw=[]
for team in protocol['teams']:
 bank={}
 for voter in team:
  p='review/'+voter+'/'
  rec,packet,votes=[get(O,p+f,ot[p+f])for f in ('receipt.json','packet.json','votes.json')]
  assert signed[voter]==rec['votes']==ot[p+'votes.json'] and rec['packet']==ot[p+'packet.json']
  assert len(packet)==len(set(h(row['question']) for row in packet))==len(votes)
  assert set(row['id'] for row in packet)==set(votes)
  for row in packet:
   q,l,r=map(h,(row['question'],row['left'],row['right']))
   assert l!=r and (q,l,r)not in bank and (q,r,l)not in bank
   bank[q,l,r]=(votes[row['id']][0],voter)
 assert len(bank)==487
 raw.append(bank)
assert len(raw)==2 and set(raw[0])=={(x,z,y)for x,y,z in raw[1]}
r=get(root,'checks/anchor-rows.json');s=get(root,'checks/anchor.json')
# Earlier archive predates safety exclusions and the 140-source restriction.
# Match only the 140 frozen prompt hashes from the actual direct ratings.
Q={a for a,b,c in raw[0]};assert len(Q)==140
pairs={k:v for k,v in pairs.items() if h(v['q'])in Q and k in single}
single={k:single[k] for k in pairs}
assert len(r)==140 and set(r)==set(pairs)==set(single) and h((root/'checks/anchor-rows.json').read_bytes())==s['rows_sha256']
M={'L1':1,'L2':2,'R1':-1,'R2':-2,'T':0,'U':None}
tri=collections.Counter();ndir=0;res=[]
for i,v in pairs.items():
 codes={}; participants=set(); q=h(v['q'])
 Y={a:{'NN':'N','YY':'Y',None:None}.get(single[i]['votes'].get(a),'U')for a in 'BHR'}
 for edge in ('BH','BR','HR'):
  if 'R' in edge and ('R' not in v or v['R'] is None):
   codes[edge]=None;continue
  a,b=(h(v[c]) for c in edge);ratings=[]
  for bank in raw:
   if (q,a,b)in bank:code,voter=bank[q,a,b];k=1
   else:code,voter=bank[q,b,a];k=-1
   assert voter not in participants
   participants.add(voter); ndir+=1
   ratings.append(k*M[code] if code!='U' else None)
  codes[edge]=ratings
 assert Y==r[i]['accept'] and r[i]['edges']==codes
 if not codes['BR']:continue
 b,hx,w=codes['BR'],codes['HR'],codes['BH']
 winner='B' if all(x in (1,2) for x in w)else 'H' if all(x in (-1,-2)for x in w)else None
 assert r[i]['direct']==winner
 directions=[]
 for m in ('strict','ordinal'):
  decisions=[]
  for x,y in itertools.product(b,hx):
   if x is None or y is None:decisions.append(None);continue
   left=(x>0>y if m=='strict' else x>y)
   right=(x<0<y if m=='strict' else x<y)
   decisions.append('B' if left else 'H' if right else None)
  ans=decisions[0]if len(set(decisions))==1 else None
  assert r[i][m]==ans
  directions.append(ans)
  tri[m,ans,winner]+=1
 res.append((winner,Y['B']=='Y',Y['H']=='Y',*directions))
assert ndir==836 and len(res)==139
def cp(k,n):
 def tail(a):
  if a==0:return 0.
  l,r=0.,1.
  for _ in range(65):
   mid=(l+r)/2
   if math.fsum(math.comb(n,x)*mid**x*(1-mid)**(n-x) for x in range(a,n+1))>=.025:r=mid
   else:l=mid
  return (l+r)/2
 return [k,n,tail(k),1.-tail(n-k)]
caps={}
for j,m in enumerate(('strict','ordinal'),3):
 v=s[m]
 assert v['has_order']==sum(row[j]!=None for row in res)
 assert v['direct_agree']==tri[m,'B','B']+tri[m,'H','H']
 assert v['direct_contradict']==tri[m,'B','H']+tri[m,'H','B']
 assert v['direct_missed']==tri[m,None,'B']+tri[m,None,'H']
 assert v['direct_unknown']==tri[m,'B',None]+tri[m,'H',None]
 assert v['found']==sum(x[1]!=x[2] and x[j]==('B' if x[1] else 'H')for x in res)
 assert v['one_accepted_missed']==sum(x[1]!=x[2] and x[j]==None for x in res)
 assert v['after']==sum(x[2 if x[j]=='H'else 1]for x in res)
 assert v['rescue']==sum(x[j]=='H' and not x[1] and x[2]for x in res)
 assert v['loss']==sum(x[j]=='H' and not x[2] and x[1]for x in res)
 caps[m]=dict(offers_order=cp(v['has_order'],len(res)),captures_decisive=cp(v['direct']-v['direct_missed'],v['direct']),agrees_given_both=cp(v['direct_agree'],v['direct_agree']+v['direct_contradict']),captures_approval=cp(v['found'],v['one_accepted']))
pack=dict(verified=True,independent_edges=ndir//2,ballots=ndir,people=20,old_pairs_hash=ot['rows.json'],opposite_order=True,panels_disjoint_per_question=True,original_entries=len(pairs),complete=len(res),matched_intervals=caps,
  all_strict_cycles=sum(b!=None and b!=a and a!=None for a,_,_,b,_ in res),
  input_pins={f:dt[f]for f in('private/initial.json','rows.json')},anchor_hash=h((root/'checks/anchor.json').read_bytes()))
p=root/'checks/anchor-audit.json';t=json.dumps(pack,sort_keys=True,indent=1)+'\n'
if p.exists():assert t==p.read_text()
else:
 with p.open('x')as f:f.write(t)
print('Independent replay',len(res),'triangles,',ndir,'raw votes. All agree.')
