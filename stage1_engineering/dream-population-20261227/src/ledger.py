"""Old IDs, grades and row digests only. No prompts, judge text, training, or inference."""
import sys,hashlib,os,json,random,math,itertools,collections,functools
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]
E=R.parent;P=E.parent
A=P/'analysis'/R.name
os.umask(0o077);os.nice(7)
refs={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(p,h):
 assert sha(p)==h and refs.setdefault(str(p.relative_to(P)),h)==h,p
def save(name,val):
 p=R/name;data=(json.dumps(val,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=1)+'\n').encode()
 if p.exists():assert p.read_bytes()==data,name
 else:
  assert not(R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(data)
 return sha(p)
def prior(name):return json.loads((R/name).read_bytes())
check(A/'DECISION.md','e9f99e30519c94977ad297926743e0ed84c0addaf428c90c7a8eeb8bad092886')
sources={
 'disagreement-20261216':'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26',
 'supply-20261216':'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108',
 'opportunity-20261216':'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3',
 'exposure-20261221':'d51f548da309e17b09ff702e775c5ba1598042e3c16e5861b1242a4686ef93f9',
 'claim-20261221':'482b66a2cc66737f581ef805dbf5ef7449405bb2ef37a2abffc3fb4c8c0889b6',
 'bridge-20261221':'ef6d3f17f1651c55ac807b175703b5823278a1a392018566fd18c9f202ecaccf',
 'batch-20261221':'931072601a93bed15d852eb34526d5b9236bf2d8f9bbe06a4c58dfc894adcbd5',
 'choice-20261227':'7a338a3f3625bd7fa6fbc82271c00d589da70104284e53683d709db71f0b12fa',
 'concordance-20261227':'61fc45fdaa43a8f74d28e112a413c24cbb6d290e170665d12bedab491e470071'}
registry={}
for k,v in sources.items():
 p=E/('dream-'+k)/'SHA256SUMS';check(p,v)
 registry[k.split('-')[0]]=(p.parent,{str(Path(j[66:])):j[:64]for j in p.read_text().splitlines()})
def old(name,file):
 folder,dig=registry[name];p=folder/file
 check(p,dig[file]);return json.loads(p.read_bytes())
for f,h in [('ours.py','22a7e1d461642dd87fbdab61d1d1bd960633c0b287f6962fa90c7e125f42afd3'),
('ours_run.py','f8ace6b0411db02c9cb97c59e0462b8157a3b045e73d97c548d74f84aad15bb1')]:
 check(P/'tsr-diag-20261109/src'/f,h)
ss='tsr-diag-20261109/out/ours_sample.json'
check(P/ss,old('disagreement','checks/origins.json')[ss])
samp=json.loads((P/ss).read_bytes())
G=set(range(5000));J=set(samp['strict_idx']);all300=set(samp['S300']);T=all300-J;h100=set(samp['S100'])
assert len(all300)==300 and len(T)==282 and len(J)==18 and T|J==all300 and h100>=J
assert (samp['seed'],samp['n_frame'],samp['n_strict'],samp['n_tie_at_5'])==(20261109,4967,18,4939)
def gaps():
 # Recover number of zero-inclusion positions in every space between sampled ranks.
 rr=sorted(random.Random(20261109).sample(range(4939),282))
 assert set(random.Random(20261109).sample(sorted(T),82))|J==h100
 omitted=0;gaps=[]
 for left,right,bottom,top in zip([-1]+sorted(T),sorted(T)+[5000],[-1]+rr,rr+[4939]):
  ids=set(range(left+1,right))-J
  outside=len(ids)-(top-bottom-1)
  assert 0<=outside<=len(ids) and not ids&T
  omitted+=outside
  gaps.append((ids,outside))
 assert omitted==43 and set.union(*(g for g,n in gaps))==G-all300
 return gaps
def limits(target,gg):
 # Min and max out-of-frame rows among this fixed target for every assignment allowed by rank gaps.
 a=b=0
 for ids,k in gg:
  a+=max(0,k-len(ids-target));b+=min(k,len(ids&target))
 c=target-G.intersection(J)
 rawlo=max(0,43-len(G-all300-target));rawhi=min(43,len(c-T))
 assert rawlo<=a<=b<=rawhi
 return dict(free=[rawlo,rawhi],ranks=[a,b])
def get():
 a=old('claim','checks/past-rows.json');b=old('bridge','checks/cross-rows.json')
 seq=old('exposure','checks/schedule.json')
 assert len(a)==len(b)==5000 and len(seq)==3965
 assert [p['i']for p in seq if p['step']is not None]==[p['i']for p in seq[:3936]]
 assert sorted(p['j']for p in seq)==list(range(3965))
 for j,r in enumerate(seq):
  i=r['i']
  assert r['position']==j and r['step']==(j//32+1 if j<3936 else None)
  assert a[i]['j']==r['j'] and a[i]['D1']['s']in('Mi','M0')
 domain={r['i']for r in seq[:3936]}
 assert len(domain)==3936
 role={}
 for i,t in enumerate(b):
  assert a[i]['i']==i==t['i'] and t['g']==a[i]['class_id']
  first=a[i]['D1'];second=t['D2']
  assert all(v==t['D1'][k]for k,v in first.items())
  if i not in domain:continue
  assert bool(t['g']=='added')==(first['s']=='M0' and 'R'not in a[i]['M1'])
  if 'H'in second:assert first['R']==second['R']
  role[i]=dict(group=t['g'],orig=first['s'],distinct=('H'in second and second['H']!=first['H']),
        route=t['route'],unique=a[i]['single'])
 assert Counter(v['group']for v in role.values())==dict(added=2499,replace_R=429,same=1008)
 D='disagreement'
 oldm=old(D,'checks/intake.json');safe=old(D,'checks/safe.json')
 meta=old(D,'rows.json');deny=set(old(D,'private/deny.json'));screen=old(D,'checks/screen.json')
 assert old(D,'checks/independent.json')['passed']
 allowed=set(safe['allow']);ban=set(safe['withheld'])|set(old(D,'checks/final-veto.json')['topics'])|set(old('supply','checks/withdrawn.json'))|set(old('opportunity','checks/withdrawn.json'))
 assert set(meta)==allowed and len(allowed)==199 and set(map(int,oldm))==all300
 direct=old('choice','checks/rows.json')
 assert len(direct)==139 and set(direct)<=allowed-ban
 singles={};pairs={}
 for i in sorted(all300):
  j=str(i);t=oldm[j];x=t['q']
  assert a[i]['q']==x and ((i in h100)==(t['panel']=='old'))
  if j not in allowed-ban:continue
  v=meta[j]
  assert v['safety']=='clear' and v['q']==x and not t['near'] and x not in deny
  v=v['votes'];u=t['hashes'];h=a[i]['D1'];f=b[i]['D2']
  assert u['H']==h['H'] and u['B']==f['H'] and t['R_locked']==h['R']==f['R']
  assert ('R'not in v)==bool(t['R_markup']) and 'B'in v and 'H'in v
  singles[i]={}
  for side in v.keys()&set('HBR'):
   e=screen[j][side]
   assert not e['historical']and not e['denied'] and u[side]not in deny and set(v[side])<=set('YNU')and len(v[side])==2
   if side=='R':assert u['R']==h['R']
   singles[i][side]=v[side]
  if j in direct:
   row=direct[j]
   assert row['single']==singles[i]
   assert all(row['length'][k]==t['length'][k]for k in 'HBR')
   pairs[i]={k:row['win'][k+'R']for k in 'HB'}
 return domain,role,singles,pairs,oldm,ban,len(allowed)
if __name__=='__main__':
 gg=gaps();dom,role,sg,ed,meta,ban,n=get()
 print('gaps',Counter(k for j,k in gg),'sample',len(sg),len(ed))
 for k in ['ALL','added','same','replace_R']:
  g={i for i in dom if k=='ALL'or role[i]['group']==k}
  print(k,len(g),len(g&J),len(g&T),len(g&sg.keys()),len(g&ed.keys()),limits(g,gg))
