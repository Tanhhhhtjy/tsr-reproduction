"""Second implementation. Derive the study again from original vote codes, never grade text."""
from pathlib import Path
from collections import defaultdict,Counter
from fractions import Fraction as F
from itertools import product
from functools import lru_cache
import hashlib,json,sys,os
import numpy as np
assert __debug__ and sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
os.nice(12)
W=Path(__file__).resolve().parents[1];root=W.parents[1]
anchors={'disagreement-20261216':'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26',
 'opportunity-20261216':'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3',
 'supply-20261216':'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108',
 'query-20261222':'ed8aec6fd34c1ffd91f7154177b601eb90d47a89b4b45df5917486cbbd779825'}
pins={};roots={};files={}
def sha(b):return hashlib.sha256(b).hexdigest()
def pinned(p,h):
 b=p.read_bytes();assert sha(b)==h,p
 pins[str(p.relative_to(root))]=h;return b
for name,h in anchors.items():
 tag=name.split('-')[0]
 roots[tag]=W.parent/('dream-'+name)
 files[tag]={str(Path(line[66:])):line[:64]for line in pinned(roots[tag]/'SHA256SUMS',h).decode().splitlines()}
def read(tag,n):
 assert n.endswith('.json')and (roots[tag]/n).resolve().is_relative_to(roots[tag])
 return json.loads(pinned(roots[tag]/n,files[tag][n]))
def local(f):return json.loads((W/f).read_bytes())
summary=local('summary.json');cost=local('checks/cost.json');matched=local('checks/matched.json')
for p,h in {**summary['pins'],**matched['added']}.items():pinned(root/p,h)
for p,field in [('checks/coded.json','rows_sha'),('checks/cost.json','curves_sha')]:
 assert sha((W/p).read_bytes())==summary[field]
early='disagreement';late='opportunity'
S=read(early,'checks/intake.json');L=read(late,'private/links.json')
assert len(L)==140 and not set(L)&set(read('supply','checks/withdrawn.json')) and read(late,'checks/withdrawn.json')==[]
units=sorted((k for k,v in L.items() if 'R' in v['tags']),key=int)
assert len(units)==139 and len({L[i]['q'] for i in units})==139
dedup={k['i']for k in read('query','private/rows.json')if k['case']=='same'and k['R'] is not None}
assert len(dedup)==137 and dedup<set(units)
for i in units:
 assert S[i]['q']==L[i]['q']and S[i]['R_locked']==L[i]['tags']['R']
 assert all(L[i]['tags'][k]==S[i]['hashes'][k] and L[i]['L'][k]==S[i]['length'][k]for k in 'HBR')
 assert len({L[i]['tags'][k]for k in 'HBR'})==3
 assert S[i]['scores']['H']==S[i]['scores']['B']==5>S[i]['scores']['R']
solo={};comparison={};flips={};judges=set()
for tag,protocol,mapping in [(early,'checks/candidate-pack.json','private/candidate-map.json'),(late,'protocol.json','private/map.json')]:
 s=read(tag,protocol);m=read(tag,mapping)
 assert len(s['teams'])==2 and set(m)==set(sum(s['teams'],[]))
 for num,team in enumerate(s['teams']):
  for r in team:
   assert r not in judges
   judges.add(r);seen=set()
   vfile='review/'+r+'/votes.json';v=read(tag,vfile);rc=read(tag,'review/'+r+'/receipt.json')
   assert rc['complete'] is True and rc['n']==len(v)==s['seats'][r]['n'] and v.keys()==m[r].keys()
   assert files[tag][vfile]==rc['votes'] and rc['packet']==s['seats'][r]['sha256']
   for blind,vals in m[r].items():
    i,k,*rest=vals
    if i not in units:continue
    assert i not in seen;seen.add(i)
    if tag==early:
     if k not in ('H','B','R'):continue
     key=i,k,num
     assert key not in solo and v[blind][0] in ['Y','U','N']
     solo[key]=v[blind][0]
    else:
     for a in 'HB':
      z=L[i]['labels'][a+'R']
      if z['pair']!=k:continue
      assert len(rest)==1 and rest[0] in (1,0)
      key=i,a,num;assert key not in comparison
      order=bool(rest[0])!=z['reverse']
      flips[key]=order
      token=v[blind][0]
      assert token in ('T','U','L1','L2','R1','R2'),repr(token[:2])
      winner='P' if token[0]==('R'if order else 'L')else 'N' if token[0] in 'LR' else '?'
      comparison[key]=winner
assert len(solo)==834 and len(comparison)==556 and len(judges)==44
def build(i,a):
 def single(t):return solo[i,t,0]+solo[i,t,1]
 assert flips[i,a,0]!=flips[i,a,1]
 t=comparison[i,a,0]+comparison[i,a,1]
 y={'PP':'forward','NN':'reverse'}.get(t,'open')
 d=S[i]['length'][a]-S[i]['length']['R']
 return dict(pos=single(a),neg=single('R'),y=y,origin=S[i]['R_source'],keep=i in dedup,
             small=int(S[i]['scores']['R']),longer=1 if d>0 else (-1 if d<0 else 0))
rows={a:[build(i,a)for i in units]for a in 'HB'}
assert rows==local('checks/coded.json')
lab=['reverse','forward','open'];modes=['pos','neg']
def ranks(r,k):return tuple((1 if k=='neg'else -1)*{'U':0,'Y':1,'N':-1}[t] for t in r[k])
def cell(r):return (r['origin'],r['small'],r['longer'])
def frac(x):
 q=F(x['n'],x['d']);assert x['value']==float(q)
 return q
def test_auc(z,rr,within=False,j=None):
 bins={k:Counter()for k in modes}
 for a in rr:
  if a['y']!='reverse':continue
  for b in rr:
   if b['y']!='forward' or (within and cell(a)!=cell(b)):continue
   for k in modes:
    for x,y in (product(ranks(a,k),ranks(b,k)) if j is None else [(ranks(a,k)[j],ranks(b,k)[j])]):
     bins[k][min(1,max(-1,x-y))]+=1
 e={}
 for k in modes:
  h=bins[k]
  assert z['pairs']*(1 if j is not None else 4)==sum(h.values())
  if not h:continue
  d=z[k];assert (h[1],h[0],h[-1])==(d['stronger'],d['tie'],d['weaker'])
  e[k]=F(1,2)+F(h[1]-h[-1],2*sum(h.values()))
  assert e[k]==frac(d['auc'])
 if e:assert e['neg']-e['pos']==frac(z['neg_minus_pos'])
def test_alert(z,rr):
 for k in modes:
  for v in 'YNU':
   vs=Counter(r['y']for r in rr for sym in r[k]if v==sym)
   expected={t:vs[t]*.5 for t in lab}
   assert z[k][v]=={**expected,'n':sum(expected.values())}
def test_boot(rr,z,ix):
 # Replicate AUC as weighted pair matrix, directly contrasting prompt i with j.
 audit={}
 idx={t:np.array([i for i,r in enumerate(rr)if r['y']==t]) for t in lab[:2]}
 for k in modes:
  b=np.array([[sum(1+(x>y)-(x<y)for x in ranks(rr[i],k)for y in ranks(rr[j],k))for j in idx['forward']]for i in idx['reverse']],dtype=np.int32)
  a=ix[:,idx['reverse']];d=ix[:,idx['forward']]
  den=8*a.sum(axis=1)*d.sum(axis=1)
  assert (den>0).all()
  audit[k]=(a@b*d).sum(axis=1)/den
 audit['neg_minus_pos']=audit['neg']-audit['pos']
 for k,v in audit.items():
  assert np.allclose(z[k],np.quantile(v,[.025,.5,.975],method='inverted_cdf'),atol=1e-14,rtol=0)
def check_curves(rr,k,z,match):
 # Each response has an independent vote draw. Integrate one row's rank against random other votes.
 typ=[tuple(sorted(ranks(r,k)))for r in rr]
 bags=Counter(typ);n=len(rr)
 assert z['worlds']==2**sum(a!=b for a,b in typ)
 @lru_cache(None)
 def admission(own):
  base=bags.copy();base[own]-=1
  # mass of (strictly ahead, tied) conditional on each possible own vote
  diff=[F(0)]*(n+1)
  for x in own:
   pmf={(0,1):F(1,2)}
   for typ2,count in base.items():
    for _ in range(count):
     new=defaultdict(F)
     for (ahead,equal),p in pmf.items():
      for u in typ2:
       new[ahead+(u>x),equal+(x==u)]+=p/2
     pmf=new
   for (a,b),p in pmf.items():
    diff[a]+=p/b;diff[a+b]-=p/b
  run=s=F(0);idx=[]
  for v in diff[:-1]:
   s+=v;run+=s
   idx.append(run)
  assert run==1
  return idx
 stats=Counter(zip(typ,[u['y']for u in rr]))
 for j in range(1,n+1):
  for l in lab:
   x=sum((amount*admission(t)[j-1]for (t,out),amount in stats.items()if l==out),F(0))
   assert x==frac(z['rank'][str(j)][l])
 gt=defaultdict(list)
 for r,t in zip(rr,typ):gt[cell(r)].append((r['y'],admission(t)[13]))
 obs=Counter();ex=Counter()
 for name,arr in gt.items():
  v=sum(p for t,p in arr)
  ref=match['by_cell']['-'.join(map(str,name))]
  assert v==frac(ref['allocation'])and len(arr)==ref['size']
  for l,p in arr:
   obs[l]+=p;ex[l]+=v/len(arr)
 for l in lab:
  assert obs[l]==frac(match['observed'][l])and ex[l]==frac(match['composition'][l])
  assert obs[l]-ex[l]==frac(match['diff'][l])
ix=np.random.Generator(np.random.PCG64(20261224)).integers(139,size=(50000,139),dtype=np.int32)
assert sha(ix.tobytes())==summary['ix_sha256']
cnt=np.zeros((50000,139),dtype=np.int32)
for j in range(ix.shape[1]):cnt[np.arange(len(ix)),ix[:,j]]+=1
def summary_count(rr):return {l:sum(r['y']==l for r in rr)for l in lab}
for k,rr in rows.items():
 z=summary['comparisons'][k]
 assert z['total']==summary_count(rr)
 test_auc(z['base'],rr);test_auc(z['same_origin_grade_length_sign'],rr,True)
 test_alert(z['by_single'],rr); test_boot(rr,z['ci'],cnt)
 for t,q in z['segments'].items():
  sub=rr if t=='all'else [r for r in rr if (r['keep'] if t=='dedup' else str(r[t.split('=')[0]])==t.split('=')[1])]
  assert q['count']==summary_count(sub),t
  test_auc(q['auc'],sub);test_alert(q['alerts'],sub)
 for j in range(2):test_auc(z['one_team'][j],rr,j=j)
 for g in modes:
  check_curves(rr,g,cost[k][g],matched['cost'][k][g])
  assert z['at_budget'][g]==cost[k][g]['rank']['14']
 for l,v in z['total'].items():assert frac(z['at_budget']['random'][l])==F(v*14,len(rr))
 q=Counter()
 for r in rr:
  v=' / '.join(r[a]if r[a] in ('YY','NN')else 'other'for a in modes)
  q[v,r['y']]+=1
 for v in z['agreement']:assert z['agreement'][v]=={t:q[v,t]for t in lab}
common=[i for i,(x,y)in enumerate(zip(rows['H'],rows['B'])) if x['y']==y['y']!='open']
trans=summary['transitions']
for k in 'HB':test_auc(trans['stable'][k],[rows[k][i]for i in common])
cross=Counter()
for old,new in product(lab,repeat=2):
 both=[(x,y)for x,y in zip(rows['H'],rows['B'])if (x['y'],y['y'])==(old,new)]
 j=trans['cells'][old+' to '+new]
 assert j['n']==len(both)
 test_alert(j['H'],[x for x,y in both]);test_alert(j['B'],[y for x,y in both])
 if sorted([old,new])!=sorted(lab[:2]):continue
 for x,y in both:
  u,v=(x,y)if old=='forward'else(y,x)
  for a,b in product('YNU','YNU'):
   cross['better' if 'YUN'.index(a)<'YUN'.index(b)else 'worse' if 'YUN'.index(a)>'YUN'.index(b)else 'equal']+=u['pos'].count(a)*v['pos'].count(b)
assert sum(cross.values())==4*trans['crossed'] and all(cross[t]==4*trans['changed']['pos'][t]for t in trans['changed']['pos'])
assert trans['changed']['neg']==dict(better=0,worse=0,equal=trans['crossed'])
for j in (-1,0,1):
 def verdict(v):return v[j]if j!=-1 else v[0]if v[0]==v[1]else 'U'
 data=matched['opinions'][str(j)]
 events=defaultdict(lambda:defaultdict(set));nm=Counter()
 for s in 'HB':
  q=Counter()
  for i,r in zip(units,rows[s]):
   x=verdict(r['pos'])+verdict(r['neg'])
   q[x,r['y']]+=1
   if x not in ('YN','NY','NN','YY'):continue
   if x in ('YY','NN'):v=r['y']
   else:
    v={'open':'unresolved','reverse':'match' if x=='NY'else 'conflict','forward':'match' if x=='YN'else 'conflict'}[r['y']]
    events['opp'][i].add(v);nm['opp']+=1
   events[x][i].add(v);nm[x]+=1
  for x in data['counts'][s]:
   assert data['counts'][s][x]=={l:q[x,l]for l in lab}
 for key,m in events.items():
  res=data['union'][key]
  assert len(m)==res['n'] and nm[key]-len(m)==res['both']
  assert Counter('+'.join(sorted(v))for v in m.values())==res['joint']
  if key in ('YN','NY','opp'):
   assert res['all_match']==sum(q=={'match'}for q in m.values())
   assert res['any_mismatch']==sum('conflict'in q for q in m.values())
   assert res['unresolved_only']==sum('unresolved'in q and 'conflict'not in q for q in m.values())
o=dict(verified=True,roots=len(units),unique_solo=len(solo),unique_direct=len(comparison),sessions=len(judges),
     opposite_order=len(flips)//2,same_family=True,raw_receipts=44,source_pins=pins,bootstrap_indices=len(ix),
     verified_budget_cells=2*2*139*3,verified_teams=2,matched_by='source/score/length sign',numpy=np.__version__,
     current={x:sha((W/x).read_bytes())for x in ['checks/coded.json','checks/cost.json','checks/matched.json','summary.json']})
out=W/'checks/independent.json';b=(json.dumps(o,sort_keys=True,indent=1)+'\n').encode()
if out.is_file():assert out.read_bytes()==b
else:
 assert not (W/'SHA256SUMS').exists()
 with out.open('xb')as f:f.write(b)
print('OK',len(pins),'pins',len(solo),'solo',len(comparison),'pair',len(units),'topics',o['verified_budget_cells'],'exact totals')
