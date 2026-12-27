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
   q[key]=(code,v,e,len(raw))
 assert all(len(slot[s])==14 for s in roots)
 return b,roots,kinds,slot,labels,omission,{s:len(t)for s,t in pm.items()}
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
from scipy.stats import binom
assert sys.flags.isolated
b,roots,kinds,slots,keys,omission,pl=archive()
rates,nvote,nseat=ballots(b,keys)
scores={i['key']:i['score'] for i in src('run/scores') if i['key'] in keys}
assert len(scores)==5592
assert len(keys)==6426
T=read('checks/layout.json')
X=read('checks/roots.json')
S=read('summary.json')
P=read('checks/selected.json')
def digest(f):return H((base/f).read_bytes())
assert S['layout']==X['plan']==digest('checks/layout.json')=='930adda9f3a180ad30ec8021cefbecdcc0da858df5c1a2962d00286c7ca45e4d'
assert S['rows']==digest('checks/roots.json')
assert set(roots)==set(T['roots'])==set(X['records'])==set(P['roots'])
perms=['HH','HT','TH','TT']
contrast_names=perms+'s0 s1 d0 d1 s d total interaction HTminusTH HTminusTT THminusTT HTminusHH THminusHH'.split()
def all_diffs(v):
 a,b,c,d=v
 return [a,b,c,d,b-a,d-c,c-a,d-b,((d-a)+(b-c))/2,((d-a)-(b-c))/2,d-a,a+d-b-c,b-c,b-d,c-d,b-a,c-a]
def brute(sets,unknown,ok):
 # Test every complete assignment to the missing answers, not all independent policy outcomes.
 keycode={k:(1<<i) for i,k in enumerate(sorted(unknown))}
 options=np.arange(1<<len(unknown),dtype='int32')
 g=set()
 out=[]
 for side in sets:
  if ok&side:out.append(np.ones(len(options),dtype=int));continue
  active=side&unknown
  g.update(active)
  out.append(((options&sum(keycode[k]for k in active))!=0).astype(int))
 d=all_diffs(out)
 return dict(zip(contrast_names,[[float(x.min()),float(x.max())]for x in d])),g
def order_label(left,right,ql,qr,p,q):
 a=ql.index(left) if left else None
 b=qr.index(right) if right else None
 if left==right:c='unchanged'
 elif a is None or b is None:c='missing'
 elif a==b:c='same' if p[left][1][:8]==p[right][1][:8] else 'other'
 else:c='rank' if qr[a] in scores and ql[b] in scores else 'eligibility'
 return dict(label=c,indices=[a,b],same_text=left==right,prior=rates.get(left,'?' if left else 'none'),post=rates.get(right,'?' if right else 'none'),
    prior_missing=not left,post_missing=not right,chars=(p[right][3]-p[left][3])if left and right else None,
    both_full=scores.get(left)==scores.get(right)==5,same_score=left!=None and right!=None and scores[left]==scores[right])
n_worlds=0
bag=defaultdict(list)
same_cnt=0
memo={}
for s in roots:
 row=T['roots'][s];B=X['records'][s];V=slots[s];canon={v[0]:v for v in V.values()}
 for k,v in canon.items():assert (k in scores)==(v[2]=='') and len(v[1])>=8
 n=[int(V['b',i][1][:8]==V['h',i][1][:8])for i in range(7)]
 assert row['same']==n and row['kind']==kinds[s] and B['n']==sum(n)
 same_cnt+=sum(n)
 pool=[];top=[];items=[]
 for k,w in enumerate(perms):
  cols=[V['b' if k&(1 if flag else 2) else 'h',i]for i,flag in enumerate(n)]
  ys=[v[0]for v in cols];yes=[v[0]for v in cols if not v[2]]
  pick=next((x for x in ys if x in scores and scores[x]==max(map(scores.get,yes))),None)
  pool.append(set(yes));top.append({pick}if pick else set());items.append((pick,ys))
  e=row['worlds'][w];a=e['cost']
  assert e['legal']==yes and e['slots']==ys and e['pick']==pick
  assert B['cost'][w]==a==dict(eligible=len(yes),chars=sum(v[3] for v in cols),overcap=sum(v[2]=='overcap'for v in cols),
   prefill_both=pl[s]*2,discarded_tokens=56 if k in (1,2)else 0,answer_tokens=sum(len(v[1])for v in cols))
 uu=pool[0]|pool[3];unknown=uu-set(rates);ok={i for i in uu if rates.get(i)=='YY'}
 n_worlds+=1<<len(unknown)
 for obj,sets in [('coverage',pool),('selected',top)]:
  ran,needed=brute(sets,unknown,ok)
  assert ran==B['ranges'][obj] and sorted(needed)==B['required'][obj]
  tags=''.join('?'if l<h else str(int(h))for l,h in (ran[k]for k in perms))
  assert B['labels'][obj]==tags[0]+tags[-1] and B['code'][obj]==tags
 assert B['ranges']['eligible']==dict(zip(contrast_names,[[v,v] for v in all_diffs(list(map(len,pool)))]))
 for k,z in P['roots'][s].items():
  i,j=perms.index(k[:2]),perms.index(k[2:])
  a0,b0=items[i];a1,b1=items[j];got=order_label(a0,a1,b0,b1,canon,V)
  assert got==z
  bag[k].append(got)
 memo[s]=B
def pm(z,up):
 if z['same_text']:return 0
 return int(z['post']=='YY' or up and z['post']=='?')-int(z['prior']=='YY'or not up and z['prior']=='?')
for k,group in P['summary'].items():
 assert len(bag[k])==459
 for label,e in group.items():
  sub,_,cond=label.partition('_')
  if sub=='any':selected=[z for z in bag[k]if z['label'] in ('rank','eligibility')]
  else:selected=[z for z in bag[k]if (sub=='all'or z['label']==sub) and
     (not cond or (cond=='full' and z['both_full'])or(cond=='notlonger'and z['chars']<=0)or(cond=='longer' and z['chars']>0))]
  ds=[z['chars']for z in selected if z['chars'] is not None]
  assert e['n']==len(selected) and e['sum_length']==sum(ds) and e['lengths']==len(ds)
  for field in ('both_full','same_score'):assert e[field]==sum(z[field]for z in selected)
  for p,q,badge in [('YY','NN','to_nn'),('NN','YY','from_nn')]:assert e[badge]==sum(z['prior']==p and z['post']==q for z in selected)
  for new,label1 in enumerate(('low','high')):
   arr=[pm(z,new)for z in selected]
   a,b1=arr.count(1),arr.count(-1)
   item=e[label1];assert (item['gain'],item['loss'],item['net'])==(a,b1,a-b1)
   assert abs(item['p']-float(binom.sf(a-1,a+b1,0.5)))<1e-12
for what,e in P['grouped'].items():
 vv=[]
 for s in roots:
  ch=P['roots'][s]
  q=[ch[x]for x in ('HHHT','THTT')if what in ('all',ch[x]['label'])or what=='reroute' and ch[x]['label']in ('eligibility','missing','rank')]
  vv.append((len(q),sum(pm(z,0) for z in q),sum(pm(z,1)for z in q)))
 assert e['fraction']==[sum(r[i]for r in vv)/2 for i in (1,2)]
 assert e['n']==sum(r[0]>0 for r in vv) and e['positive']==sum(r[1]>0 for r in vv)and e['negative']==sum(r[2]<0 for r in vv)
assert P['both_possible']=={a:all(P['summary'][b+a]['all']['high']['p']<=0.05 for b in ('HH','TT'))for a in ('HT','TH')}
def check(rows,t):
 assert t['n']==len(rows)
 for obj in ('coverage','selected','eligible'):
  for name in contrast_names:
   assert list(np.sum([b['ranges'][obj][name]for b in rows],axis=0))==t[obj][name]
 for w in perms:
  for name in t['cost'][w]:assert t['cost'][w][name]==sum(b['cost'][w][name]for b in rows)
 for name in ('coverage','selected','both'):
  sets=[set(sum((b['required'][v]for v in ['coverage','selected']if name in ('both',v)),[]))for b in rows]
  n=len(set.union(*sets));assert t['needs'][name]==dict(papers=n,judgments=2*n,roots=sum(bool(z)for z in sets))
check(list(memo.values()),S['by']['all'])
for section,field in [('by_cover',lambda b:b['labels']['coverage']),('by_pick',lambda b:b['labels']['selected']),('by_kind',lambda b:b['kind']),('by_same',lambda b:str(b['n']))]:
 for value,t in S['by'][section].items():check([b for b in memo.values()if field(b)==value],t)
assert same_cnt==1729
summary=dict(check='PASS',code=digest('src/independent.py'),original_sha=H(manifest),linked_files=len(pins),roots=len(roots),prompts=len(pl),
 slot_count=len(keys),legal=len(scores),omitted=dict(omission),individual_votes=nvote,packets=nseat,reviewed_answers=len(rates),
 unknown=len(scores)-len(rates),distinct_per_root_completions_summed=n_worlds,overlap=same_cnt,
 exact_tests=sum(len(v)*2 for v in P['summary'].values()),disjoint_decisions=len(memo)*len(bag),hashes={x:digest(x)for x in ['checks/layout.json','checks/roots.json','summary.json','checks/selected.json']})
w=(base/'checks/independent.json')
data=(json.dumps(summary,sort_keys=True,indent=2)+'\n').encode()
if w.exists():assert w.read_bytes()==data
else:w.write_bytes(data)
print(data.decode())
