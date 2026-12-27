"""Alternate source. Decode position and the grade code, never pass texts to any routine."""
import sys,os,json,hashlib,itertools,collections,math,random
from pathlib import Path
from collections import Counter,defaultdict
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077);os.nice(5)
root=Path(__file__).resolve().parents[1];P=root.parents[1];E=root.parent
sig=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def write(p,data):
 b=(json.dumps(data,sort_keys=True,ensure_ascii=False,indent=1,allow_nan=False)+'\n').encode()
 if p.exists():assert p.read_bytes()==b
 else:
  assert not(root/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(b)
 return sig(p)
decks={}
pins={}
for n,date,v in [('batch','21','931072601a93bed15d852eb34526d5b9236bf2d8f9bbe06a4c58dfc894adcbd5'),
 ('bridge','21','ef6d3f17f1651c55ac807b175703b5823278a1a392018566fd18c9f202ecaccf'),
 ('disagreement','16','9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26'),
 ('opportunity','16','9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3'),
 ('supply','16','0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108'),
 ('claim','21','482b66a2cc66737f581ef805dbf5ef7449405bb2ef37a2abffc3fb4c8c0889b6')]:
 m=E/('dream-'+n+'-202612'+date)/'SHA256SUMS'
 assert sig(m)==v
 pins[str(m.relative_to(P))]=v
 decks[n]={str(Path(j[66:])):(m.parent/j[66:],j[:64])for j in m.read_text().splitlines()}
def read(n,k):
 p,h=decks[n][k];assert sig(p)==h
 pins[str(p.relative_to(P))]=h
 return load(p)
D='disagreement';O='opportunity'
def rebuild():
 sam=P/'tsr-diag-20261109/out/ours_sample.json';assert sig(sam)=='c8c4b5c4a799f580f9af932697da1fc64af693723d1190288bd5bcbbc192f494'
 pins[str(sam.relative_to(P))]=sig(sam)
 draw=load(sam)
 a=read('batch','checks/blocks.json')['Mf1'];b=read('bridge','checks/cross-rows.json')
 training={};assert len(a)==123
 for step,item in enumerate(a,1):
  assert step==item['step'] and len(item['records'])==32
  for at in item['records']:
   i=at['i'];assert i not in training and at['kind']==b[i]['g'] and i==b[i]['i']
   training[i]=at['kind']
 activated=set(training)
 assert len(training)==3936
 log=read(D,'checks/intake.json');qualified=read(D,'checks/safe.json')
 cleared=set(qualified['allow'])-set(read('supply','checks/withdrawn.json'))-set(read(O,'checks/withdrawn.json'))-set(read(D,'checks/final-veto.json')['topics'])
 assert len(set(log))==300 and sorted(map(int,log))==draw['S300']
 past=read('claim','checks/past-rows.json')
 assert all(t['q']==past[int(k)]['q']for k,t in log.items())
 LL=read(O,'private/links.json')
 single={};direct={};people=defaultdict(set);seen=set();flip={}
 for s in (D,O):
  plan,mp=(read(s,'checks/candidate-pack.json'),read(s,'private/candidate-map.json'))if s==D else(read(s,'protocol.json'),read(s,'private/map.json'))
  for half,team in enumerate(plan['teams']):
   for actor in team:
    sub='review/'+actor+'/'
    head=read(s,sub+'receipt.json')
    sheet=read(s,sub+'votes.json')
    assert head['complete'] and head['packet']==plan['seats'][actor]['sha256']
    assert head['votes']==decks[s][sub+'votes.json'][1] and len(sheet)==head['n'] and sheet.keys()==mp[actor].keys()
    seen.add((s,actor))
    for code,raw in mp[actor].items():
     j=raw[0];k=raw[1];i=int(j)
     if j not in cleared:continue
     if s==D:
      if k not in ('B','H','R'):continue
      z=sheet[code][0];assert z in 'YNU' and len(z)==1
      assert (i,k,half)not in single
      single[i,k,half]=z
     else:
      if 'R'not in LL[j]['tags']:continue
      keys=[s0 for s0 in ('BR','HR')if LL[j]['labels'][s0]['pair']==k]
      if not keys:continue
      name,=keys
      assert all(LL[j]['tags'][t]==log[j]['hashes'][t]for t in 'BHR')
      z=sheet[code][0];assert z in ('L1','L2','R1','R2','T','U')
      reverse=bool(LL[j]['labels'][name]['reverse'])^bool(raw[2])
      assert (i,name[0],half)not in direct
      flip[i,name[0],half]=reverse
      direct[i,name[0],half]=('R'if ((z[0]=='R')!=reverse)else 'E') if z[0]in 'LR'else'?'
     assert actor not in people[i]
     people[i].add(actor)
 known={};ee={};activeB=set()
 for i in activated:
  c=b[i]['D1'];d=b[i]['D2']
  if 'H'in d:
   assert c['R']==d['R']
   if d['H']!=c['H']:activeB.add(i)
 for j in sorted(cleared):
  i=int(j);record=log[j];a=b[i]['D1'];f=b[i]['D2']
  assert record['q']==past[i]['q']and record['R_locked']==a['R']==f['R']
  assert record['hashes']['H']==a['H']and record['hashes']['B']==f['H']
  known[i]={k:''.join(single[i,k,half]for half in (0,1)) for k in ('HB'if record['R_markup']else 'HBR')}
  if (i,'H',0)in direct:
   ee[i]={k:''.join(direct[i,k,h]for h in (0,1))for k in 'HB'}
   assert all(flip[i,k,0]!=flip[i,k,1]for k in 'HB')
 assert len(direct)==4*len(ee)==556 and len(single)==2*sum(map(len,known.values()))
 # Reconstruct indices from old seed via sparse rejection for n=4939 and n=282 (N>277).
 def draw_without_replacement(n,k,array):
  rand=random.Random(20261109)
  v=[];bag=list(range(n))
  while len(v)<k:
   m=n-len(v)if array else n
   j=m
   while j>=m:j=rand.getrandbits(m.bit_length())
   if array:
    v.append(bag[j]);bag[j]=bag[m-1]
   elif j not in v:v.append(j)
  return sorted(v)
 old_strict=set(draw['strict_idx'])
 ids=set(draw['S300']);ties=sorted(ids-old_strict)
 sel=draw_without_replacement(4939,282,False)
 nested=draw_without_replacement(282,82,False)
 assert old_strict|{ties[h]for h in nested}==set(draw['S100'])
 rank=dict(zip(ties,sel))
 info=dict(singles=len(single),pair_votes=len(direct),sessions=len(seen),single_rows=len(known),direct_rows=len(ee),selected_ranks=len(rank),random_seed=draw['seed'])
 return training,activeB,known,ee,rank,old_strict,info
if __name__=='__main__':print(rebuild()[-1])
