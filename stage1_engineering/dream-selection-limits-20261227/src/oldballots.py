"""Raw blind identifiers and vote codes only. Independent graph count and path logic."""
from pathlib import Path
import collections,hashlib,itertools,json,math,os,sys
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
R=Path(__file__).resolve().parents[1];P=R.parent.parent
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads((R/p).read_bytes())
inv={};refs={}
def assert_h(p,k):
 assert h(p)==k;refs[str(p.relative_to(P))]=k
for d,k in zip(['opportunity','disagreement'],['9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3','9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26']):
 root=R.parent/('dream-'+d+'-20261216');p=root/'SHA256SUMS'
 assert_h(p,k)
 inv[d]={str(Path(s[66:])):(root/s[66:],s[:64])for s in p.read_text().splitlines()}
def ref(d,name):
 p,k=inv[d][name]
 assert_h(p,k)
 return read(p)
O,D='opportunity','disagreement';L=ref(O,'private/links.json');S=ref(D,'checks/intake.json')
items={i:t for i,t in L.items() if 'R'in t['tags']}
assert len(items)==139
for i,t in items.items():
 assert t['q']==S[i]['q'] and len({t['tags'][c]for c in 'BHR'})==3
 assert all(t['tags'][c]==S[i]['hashes'][c]for c in 'BHR')
rels=['BH','BR','HR'];ids=collections.defaultdict(set)
grade={};edge={};rotation={}
for tag,protocol,mapping in [(D,'checks/candidate-pack.json','private/candidate-map.json'),(O,'protocol.json','private/map.json')]:
 plan=ref(tag,protocol);key=ref(tag,mapping)
 for side,group in enumerate(plan['teams']):
  for reviewer in group:
   path='review/'+reviewer+'/'
   z=ref(tag,path+'receipt.json');v=ref(tag,path+'votes.json')
   assert z['complete']and z['votes']==inv[tag][path+'votes.json'][1] and z['packet']==plan['seats'][reviewer]['sha256']
   assert set(key[reviewer])==set(v)and z['n']==len(v)
   for eid,data in key[reviewer].items():
    i,slot,*rest=data
    if i not in items:continue
    val=v[eid][0]
    if tag==D:
     if slot not in list('BHR'):continue
     assert val in ['Y','N','U']and(i,slot,side)not in grade
     grade[i,slot,side]=val
    else:
     vs=[a for a in rels if L[i]['labels'][a]['pair']==slot]
     if not vs:continue
     assert len(vs)==1 and val in ['L1','L2','R1','R2','T','U'] and len(rest)==1
     e=vs[0];assert(i,e,side)not in edge
     rev=bool(rest[0])!=L[i]['labels'][e]['reverse']
     oriented=e[::-1]if rev else e
     edge[i,e,side]=(oriented[int(val[0]=='R')],int(val[1]))if val[0]in 'LR'else ('?',0)
     rotation[i,e,side]=rev
    assert reviewer not in ids[i]
    ids[i].add(reviewer)
assert len(grade)==len(edge)==834 and all(len(y)==12 for y in ids.values())
assert all(rotation[i,a,0]!=rotation[i,a,1]for i in items for a in rels)

assert len(ids)==139
assert len(set.union(*(set(t)for t in ids.values())))==44
def check_old():
 def code(c):
  a,b=c
  return a if a==b else 'U'
 view={}
 for i,t in items.items():
  ids0={};length={}
  for u in 'BHR':
   ids0[u]=hashlib.sha256(b'dream-pair-risk-20261224'+bytes([0])+bytes.fromhex(t['q']+t['tags'][u])).hexdigest()
   length[u]=S[i]['length'][u]
  x={c:code([grade[i,c,0],grade[i,c,1]]) for c in 'BHR'}
  wins={e:edge[i,e,0][0]if edge[i,e,0][0]==edge[i,e,1][0]else'?'for e in rels}
  view[i]=dict(grade=x,win=wins,strong={e:all(edge[i,e,j][1]==2 for j in (0,1)) and wins[e]!='?'for e in rels},
   length=length,key=ids0,origin={'M0':'M0','Mi':'M1'}[S[i]['R_source']])
 return view
if __name__=='__main__':
 print(len(check_old()),len(grade),len(edge))
