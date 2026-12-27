"""Standalone recount. Inputs are linked by the upstream manifest; no import from the main implementation."""
from pathlib import Path
import sys,json,hashlib,re,math,os
from itertools import groupby,product,combinations
from collections import defaultdict,Counter
import numpy as np
assert not os.getenv('CUDA_VISIBLE_DEVICES') and __debug__
base=Path(__file__).resolve().parents[1]
D=base.parent/'dream-fresh-20261216'
def H(b):return hashlib.sha256(b).hexdigest()
def read(f):return json.loads((base/f).read_bytes())
pins={}
def src(f):
 name=f+'.json'; v=(D/name).read_bytes()
 assert H(v)==hist[name]
 pins[name]=hist[name]
 return json.loads(v)
manifest=(D/'SHA256SUMS').read_bytes()
assert H(manifest)=='b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa'
hist={str(Path(row[66:])):row[:64] for row in manifest.decode().splitlines()}
def group(c):
 return sum(n*(n-1) for n in c.values())
def cross(a,b):return sum(d*b[p] for p,d in a.items())
def nohit(i,a,b,m):
 # number of subsets of size m containing all j with b[j]==i, excluding all j with a[j]==i
 pos={x for x,y in enumerate(b) if y==i}
 neg={x for x,y in enumerate(a) if y==i}
 if pos&neg or len(pos)>m:return 0
 return math.comb(7-len(pos|neg),m-len(pos))
def row(x,y):
 a,b=Counter(x),Counter(y)
 z=len(set(a)|set(b))
 r={'h':group(a),'b':group(b),'dup_h':len(a),'dup_b':len(b),'delta_unique':len(b)-len(a)}
 r['matched']=sum(i==j for i,j in zip(x,y))
 r['delta']=r['b']-r['h']
 r['ht']=cross(a,b)-r['matched']
 r['sq']=sum((a[v]-b[v])**2 for v in set(a)|set(b))-2*(7-r['matched'])
 for k in (3,4):r['m'+str(k)]=35*z-sum(nohit(i,x,y,k) for i in set(a)|set(b))
 return r
def archive():
 b=src('checks/ballots')
 roots=sorted(set(src('run/order'))-set(b['all_risk']))
 assert len(roots)==459
 verified=set(roots)
 kinds={i['id']:i['kind'] for i in src('inputs/questions') if i['id'] in verified}
 slot=defaultdict(dict);pm={};labels={};omission=Counter()
 for a,j in product('hb',range(4)):
  z=src('raw/'+a+str(j))
  assert z['model'].split('/')[-1]=={'b':'Mf1','h':'M1'}[a]
  for r in z['rows']:
   s=r['id']
   if s not in verified:continue
   i=r['slot'];key=(a,i);q=slot[s]
   assert key not in q
   assert r['seed']==int.from_bytes(hashlib.sha256(('dream-fresh-20261216|%s|%d'%(s,i)).encode()).digest()[:4],'big')%(2**31-1)
   assert pm.setdefault(s,r['prompt_ids'])==r['prompt_ids']
   v=tuple(r['token_ids'])
   assert v[-1]==128001 and r['finish']=='stop' and len(v)<=1024
   raw=r['text'];code=H(s.encode()+bytes(1)+raw.strip().encode())
   assert H(raw.encode())==r['output_hash'] and code not in labels
   labels[code]=(s,key)
   e='reserved' if re.search(r'<\||\|>|</?response>|\x00',raw,re.I)else ''
   if len(raw)>2500:e='overcap'
   if e:omission[e]+=1
   q[key]=(code,v,e)
 assert all(len(slot[s])==14 for s in roots)
 return b,roots,kinds,slot,labels,omission
def ballots(b,labels):
 res=defaultdict(list);n=0;used=0
 for j,z in b['hashes'].items():
  links=src('private/'+j+'-map')
  r=src('checks/'+j+'-pack');g=src('checks/'+j+'-joined')
  assert hist['private/'+j+'-map.json']==r['map_sha'] and z==hist['checks/'+j+'-joined.json']
  for t,team in enumerate(r['teams']):
   for a in team:
    n+=1;path='review/'+a+'/'
    seal=src(path+'receipt')
    x=src(path+'votes')
    assert seal['votes']==hist[path+'votes.json'] and seal['complete'] and set(x)==set(links[a])
    assert g['seals'][a]['receipt']==hist[path+'receipt.json']
    for y,v in x.items():
     s,k=links[a][y]
     if k in labels:
      assert s==labels[k][0] and len(res[k])==t and g['votes'][k][t]==v[0] and v[0] in 'YNU'
      res[k].append(v[0]);used+=1
 assert len(res)==2942 and used==5884
 assert all(len(z)==2 for z in res.values())
 return {k:''.join(v) for k,v in res.items()},used,n
def prefix_check(roots,kind,slots,ref):
 checked=0;full={}
 for depth in (1,8,32,1024):
  scores=ref['values'][str(depth)]
  comb=defaultdict(lambda:[[],[]]);rows=[];within=Counter()
  for s in roots:
   x,y=([slots[s][a,j][1][:depth] for j in range(7)]for a in 'hb')
   new=row(x,y)
   assert ref['roots'][s][str(depth)]==new and kind[s]==ref['roots'][s]['kind']
   for i,arr in enumerate((x,y)):
    for p in arr:comb[p][i].append(s)
   for n in ('h','b','ht'):within[n]+=new[n]
   rows.append((s,new));checked+=1
  sums=Counter()
  for a,b in comb.values():
   if len(a)+len(b)<2:continue
   ac=Counter(a);bc=Counter(b)
   sums['hh']+=sum(n*(len(a)-n)for n in ac.values())
   sums['bb']+=sum(n*(len(b)-n)for n in bc.values())
   sums['hb']+=sum(n*(len(b)-bc[key])for key,n in ac.items())
  d=scores['diff']
  assert all(sums[k]==d[k] for k in ('hh','hb','bb'))
  assert d['den']==459*458*49
  assert d['delta']==(sums['bb']-sums['hh'])/d['den']
  assert d['sq']==(sums['bb']+sums['hh']-2*sums['hb'])/d['den']
  for key,r in [('*',scores['full']),*scores['by'].items()]:
   batch=[v for s,v in rows if key=='*' or kind[s]==key]
   n=len(batch);assert n==r['den']
   tot={tag:sum(z[tag]for z in batch)for tag in batch[0]}
   assert tot==r['counts']
   for name,k in zip(['h','b','cross','matched','sq','delta','h_count','b_count','m3_count','m4_count'],['h','b','ht','matched','sq','delta','dup_h','dup_b','m3','m4']):
    assert r[name]==tot[k]/(n*(35 if k in ['m3','m4']else 1 if k.startswith('dup')else 7 if k=='matched' else 42))
   assert [r[z]for z in ['more','same','less']]==[sum(np.sign(v['delta_unique'])==i for v in batch)for i in (1,0,-1)]
  full[str(depth)]=np.array([[i[k]for s,i in rows]for k in ('delta','sq','delta_unique')],dtype=np.int64)
 # Same RNG stream, different accumulation and percentile algorithm
 cnt=np.random.Generator(np.random.PCG64(20261227));d={k:[]for k in full}
 for j in range(40):
  ix=cnt.integers(459,size=(500,459))
  weights=np.array([np.bincount(ar,minlength=459) for ar in ix])
  for k in full:d[k].append(weights@full[k].T)
 mx=0
 for depth,tabs in d.items():
  vals=np.sort(np.concatenate(tabs),axis=0)
  for i,k in enumerate(('delta','sq','delta_unique')):
   xs=vals[:,i];den=459*(42 if i<2 else 1)
   hi=(xs[19499]+(xs[19500]-xs[19499])*0.025)/den
   lo=(xs[499]+(xs[500]-xs[499])*0.975)/den
   z=ref['values'][depth]['ci'][k]
   mx=max(mx,abs(lo-z[0]),abs(hi-z[1]))
 assert mx<1e-12
 return checked,mx
def pfxmin(u,v):
 for n in range(1,1+min(len(u),len(v))):
  if u[:n]!=v[:n]:return n-1
 return min(len(u),len(v))
def ground(roots,kinds,slot,rates,data,over):
 ntest=0
 sc={e['key']:e['score'] for e in src('run/scores')}
 labels=Counter()
 for s in roots:
  g=data['roots'][s];z=over['roots'][s];t=slot[s]
  assert z['source']==g['state'] and g['kind']==kinds[s]
  positive={k for k,(code,_,why) in t.items() if rates.get(code)=='YY'}
  negative={k for k,(code,_,why) in t.items() if rates.get(code)=='NN'}
  ok={k for k in t if not t[k][2]}
  assert positive|negative<=ok
  labels.update(rates.get(t[k][0],'unread') for k in ok)
  chosen=set()
  for a,i in positive:
   assert z['pairs'][a]['slot']==i
   other=t['b' if a=='h' else 'h',i]
   assert z['pairs'][a]['other']==(other[2] or rates.get(other[0],'unread'))
   assert z['pairs'][a]['k']==pfxmin(t[a,i][1],other[1])
  assert len(positive)==len(z['pairs'])
  for k in (1,8,32,64,1024):
   sig={i:r[1][:k]for i,r in t.items()}
   c=Counter({x:0 for x in ['same','within','off','bound','bound_arm','pairs','same_n','within_n','off_n','has','excluding_match']})
   for i,j in product(positive,negative):
    if sig[i]==sig[j]:
     c['pairs']+=1
     name='within' if i[0]==j[0] else 'same' if i[1]==j[1] else 'off'
     c[name]+=1;c[name+'_n']=1;c['has']=1
     if name!='same':c['excluding_match']=1
   for by,tag in [(False,'bound'),(True,'bound_arm')]:
    grouped=defaultdict(list)
    for key in positive|negative:grouped[(sig[key],key[0] if by else '*')].append(key in positive)
    c[tag]=sum(min(sum(w!=r for w in group)for r in (0,1))for group in grouped.values())
   assert dict(c)==z['col'][str(k)]
  sig={i:r[1][:8] for i,r in t.items()}
  for arm in 'hb':
   active=[i for i in sorted(ok)if i[0]==arm and sc[t[i][0]]!=None]
   if active:chosen.add(max(active,key=lambda p:sc[t[p][0]]))
   assert len(positive&set(active))<=1
  do={i for i in ok if not any(j[0]==i[0] and sig[j]==sig[i] and j[1]<i[1] for j in ok)}
  keep=ok-{i for i in ok if any(j[0]==i[0] and sig[i]==sig[j] and j!=i for j in chosen)}
  unseen=sorted(i for i in ok if t[i][0] not in rates)
  combos=[set(x for x,y in zip(unseen,u)if y)|positive for u in product((0,1),repeat=len(unseen))]
  for a in ('h','b','either'):
   f=g[a];srca={i for i in ok if i[0]==a or a=='either'}
   assert f['eligible']==len(srca) and f['seen']==len(srca-set(unseen))
   assert f['coverage']==bool(positive&srca) and all(bool(c&srca)==f['coverage'] for c in combos)
   pairs=[(i,j)for i,j in product(positive&srca,negative&srca)if sig[i]==sig[j]]
   assert f['split_roots']==bool(pairs) and f['split_pairs']==len(pairs)
   assert f['split_prefixes']==len({sig[i]for i,j in pairs})
   if a!='either':
    cx=chosen&srca;yx=positive&srca
    assert f['chosen']==bool(cx&yx) and f['miss']==bool(yx and not cx&yx) and f['miss_nn']==bool(yx and cx&negative)
    for k,code in ((1,'same_miss_k1'),(8,'same_miss'),(32,'same_miss_k32'),(1024,'same_miss_k1024')):
     assert f[code]==sum(i!=j and t[i][1][:k]==t[j][1][:k] for i,j in product(cx,yx))
    assert f['same_miss_nn']==bool(f['same_miss'] and cx&negative)
    assert f['same_miss_equal_max']==sum(i!=j and sig[i]==sig[j] and sc[t[i][0]]==sc[t[j][0]] for i,j in product(cx,yx))
   for style,allowed in [('skip',do),('keep_choice',keep)]:
    mask=allowed&srca
    possible=[int(bool(c&mask)) for c in combos]
    assert f[style+'_left']==len(mask) and f[style+'_saved']==len(srca-mask)
    assert f[style+'_keep_min']==min(possible) and f[style+'_keep_max']==max(possible)
    assert f[style+'_lost_low']==f['coverage']-max(possible) and f[style+'_lost_high']==f['coverage']-min(possible)
    assert f[style+'_no_survivors']==(len(srca)>0 and len(mask)==0)
    ntest+=len(combos)
 assert dict(labels)==over['labels']
 return ntest
def recalc_aggregates(data,over):
 for facet,key in [(None,'all'),('state','by_coverage'),('change','by_change'),('kind','by_kind')]:
  for lvl,agg in ([('*',data['stats']['all'])] if not facet else data['stats'][key].items()):
   roots=[s for s,r in data['roots'].items() if not facet or r[facet]==lvl]
   assert len(roots)==agg['n']
   for a in ['h','b','either','openings']:
    assert {i:sum(data['roots'][s][a][i] for s in roots) for i in agg[a]}==agg[a]
   if not facet or facet=='state':
    obj=over['split'][lvl] if facet else over['all']
    for k,sub in obj['joint'].items():
     tt=Counter()
     for s in roots:tt.update(over['roots'][s]['col'][k])
     assert dict(+tt)==sub
    for a in 'hb':
     records=[over['roots'][s]['pairs'][a]for s in roots if a in over['roots'][s]['pairs']]
     y=obj[a];xs=[r['k']for r in records if r['other']=='NN']
     assert y['n']==len(records) and y['other']==dict(Counter(r['other']for r in records))
     assert all(y['nn'][k]==sum(int(k)<=x for x in xs) for k in y['nn'])
     assert y['nnmax']==max(xs,default=None) and y['n_dist']==dict(Counter(map(str,xs)))
b,roots,kinds,slots,keys,omission=archive()
primary=read('checks/primary.json')
checked,mx=prefix_check(roots,kinds,slots,primary)
label,nvote,nseat=ballots(b,keys)
data=read('checks/supply.json');over=read('checks/overlap.json')
n=ground(roots,kinds,slots,label,data,over)
recalc_aggregates(data,over)
report=read('summary.json')
assert report['primary']==primary['values'] and report['connection']==data['stats']
assert report['positive']==(primary['values']['8']['ci']['delta'][0]>0)
assert all(H((base/f'checks/{nm}.json').read_bytes())==v for k,v in report['pins'].items() for nm in ['primary' if k=='tokens' else k])
out=dict(checked_tuples=checked,roots=len(roots),votes=nvote,source_packets=nseat,eligible=len(keys)-sum(omission.values()),skipped=omission,
    bootstrap_error=mx,assignments_for_all_tests=n,manifest=H(manifest),pins=pins,script=H(Path(__file__).read_bytes()),
    summary=H((base/'summary.json').read_bytes()),overlap=H((base/'checks/overlap.json').read_bytes()),verified=True)
raw=(json.dumps(out,sort_keys=True,indent=1)+'\n').encode()
target=base/'checks/independent.json'
if target.exists():assert target.read_bytes()==raw
else:target.write_bytes(raw)
print({k:v for k,v in out.items() if k not in ('pins','summary','overlap','script','manifest')})
