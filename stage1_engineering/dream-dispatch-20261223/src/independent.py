"""Reconstruct from the historical paired slot audit by rank and slot capacities."""
import sys,math,itertools
from pathlib import Path
from fractions import Fraction
from functools import lru_cache
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan()
check(R/'checks/lock.json','1e9b97408043bcb1f17ffaa5ec32d568c11b5e8ab7ce8253f4fc8dee4a7b3aac')
check(R/'checks/results.json','056fc0341cea8cb5fce6754889f3e2c3a16c89db9457558e669f4f07b1cfbb82')
claim=get('checks/results.json');check(R/'checks/grid.json',claim['grid']);grid=get('checks/grid.json')
seal=get('checks/lock.json');check(R/'checks/choices.json',seal['hash'])
cmp=get('checks/choices.json');idx={a:n for n,a in enumerate(cmp['allocations'])}
rec=old('slots','checks/paired-slots.json');audit=old('slots','checks/early-independent.json')
link=old('slots','checks/binding.json')
check(groups['slots'][0]/'checks/paired-slots.json',link['rows'])
assert audit['verified']and audit['all_requests']==12018
assert {v['root'] for v in rec}==set(cmp['rows'])
# Generation lengths and rating lengths, indexed separately.
calls={(g['root'],g['arm'],g['slot']):g for g in fresh('run/slots') if g['root']in cmp['rows']}
tokens={g['key']:g['tokens']for g in fresh('run/scores')if g['root']in cmp['rows']}
N=len(rec);assert N==459
def config():
 for h in range(8):
  for t in range(8):yield 'h%dt%d'%(h,t),[('h',s)for s in range(h)]+[('b',s)for s in range(t)]
 for b in itertools.product('hb',repeat=7):
  m=sum(2**i for i,z in enumerate(b)if z=='b')
  yield 's%03d'%m,[(c,i)for i,c in enumerate(b)]
cfg=dict(config())
tot={name:Counter()for name in cfg};checks=Counter();order=Counter();balance=defaultdict(Counter);chg=defaultdict(Counter);work=defaultdict(Counter)
def charge(v,jobs,c):
 for key in jobs:
  a,d,h=v[key];flag='t'if key[0]=='b'else 'h'
  c[flag+'g']+=1;c[flag+'w']+=d
  if a['score']is not None:c[flag+'j']+=1;c[flag+'v']+=h
def extend(c):
 return dict(c,g=c['hg']+c['tg'],j=c['hj']+c['tj'],out_g=c['hw']+c['tw'],out_j=c['hv']+c['tv'],out=c['hw']+c['tw']+c['hv']+c['tv'])
for orig in rec:
 root=orig['root'];prev=cmp['rows'][root];v={};label={None:'blank'};at={}
 for arm in 'bh':
  for q in orig[arm]['slots']:
   k=(arm,q['slot']);r=calls[(root,*k)]
   assert q['key']==r['key'] and (r['excluded']is None)==(q['grade']is not None)==(q['score']is not None)
   v[k]=(q,r['tokens'],tokens.get(q['key'],0))
   at[k]=q['slot']+(7 if arm=='h'else 0)
   item=prev['deck'][at[k]]
   assert item==dict(id=q['key']if q['grade']else None,digest=r['sha']if q['grade']else None,s=q['score'],w=r['tokens'],v=tokens.get(q['key'],0))
   if q['grade']:label[k]=q['grade']
   checks['generations']+=1;checks['ratings']+=int(bool(q['grade']))
   checks['unread']+=q['grade']=='?'
 ordered=sorted([k for k in v if k in label],key=lambda u:(-v[u][0]['score'],u))
 target=ordered[0] if ordered else None
 before={'H':next((k for k in ordered if k[0]=='h'),None),'T':next((k for k in ordered if k[0]=='b'),None),'full':target}
 assert all(label[k]!='?'for k in before.values())
 for a in ('H','T'):
  if before[a]:assert v[before[a]][0]['score']==5
 at[None]=-1
 assert at[target]==prev['top']
 first=14 if target is None else at[target]+1
 block=next(k for k in [1,2,4,7,8,9,11,14]if k>=first)
 assert first==prev['one'] and block==prev['block']
 for part,k in [('one',first),('block',block)]:
  charge(v,[q for q,j in at.items() if 0<=j<k],work[part])
  order[part,k]+=1
  selected=next((q for q in ordered if at[q]<k),None)
  assert selected==target
  if target is not None:assert prev['deck'][at[selected]]['digest']==calls[(root,*target)]['sha']
  checks[part+'_identical']+=int(target is not None)
  checks[part+'_blank']+=int(target is None)
  checks[part+'_yes']+=int(label[target]=='Y')
 charge(v,list(v),work['both_all'])
 for name,a in [('H','h'),('T','b')]:
  cutoff=before[name][1]+1 if before[name] else 7
  viewed=[(a,k)for k in range(cutoff)]
  charge(v,viewed,work[name+'_early']);charge(v,viewed,work['both_early'])
 if first>7:
  checks['spill']+=1;checks['extra']+=first-7;checks['saved_by_H']+=target is not None;checks['saved_Y']+=int(label[target]=='Y')
  if target is not None:checks['last_H_needed']+=int(target[1]==6)
 if target is not None:checks['last_T_needed']+=int(target==('b',6))
 for name,jobs in cfg.items():
  k=next((k for k in ordered if k in jobs),None)
  assert at[k]==prev['index'][idx[name]]
  assert (k==target and k is not None)==(target in jobs)
  stats=tot[name];grade=label[k];stats[grade]+=1
  charge(v,jobs,balance[name])
  if k:stats['t_selected' if k[0]=='b'else'h_selected']+=1
  if k==target:stats['both_blank'if k is None else'answer_equal']+=1
  else:
   stats['draft_changed' if k else 'lost_to_blank']+=1
   stats['full_t_omitted' if target[0]=='b'else'full_h_omitted']+=1
  stats['pool_lo']+=bool({'Y'}&{label.get(t)for t in jobs})
  stats['pool_hi']+=bool({'Y','?'}&{label.get(t)for t in jobs})
  for b,prev_key in before.items():chg[name,b][label[prev_key]=='Y',grade]+=1
  checks['assignments']+=1
assert checks['assignments']==N*192 and checks['unread']==2650
for k,u in work.items():
 assert Counter(extend(u))==Counter(claim['stop']['work'][k])
for part in ('one','block'):
 assert {str(n):q for (k,n),q in order.items()if k==part}==claim['stop']['histogram'][part]
for z in ('spill','extra','saved_by_H','saved_Y'):assert claim['stop']['breakdown'][z]==checks[z]
# Exact finite binomial sums using recurrence to check both feasible endpoints.
@lru_cache(None)
def exact(a,b):
 n=a+b;u=1;c=1
 for k in range(1,min(a,b)+1):
  u=u*(n-k+1)//k;c+=u
 return float(min(Fraction(c*2,2**n),1))
for name,row in grid.items():
 c=tot[name]
 assert row['selected']==[c['Y'],c['Y']+c['?']]
 assert row['potential']==[c['pool_lo'],c['pool_hi']]
 assert row['t']==sum(a=='b'for a,_ in cfg[name])
 assert row['h']==sum(a=='h'for a,_ in cfg[name])
 assert row['different_seeds']==len({a[1]for a in cfg[name]})
 for a in ('answers','reproduction'):
  assert all(c[z]==value for z,value in row[a].items())
 assert Counter(row['cost'])==Counter(extend(balance[name]))
 for k,d in row['compared'].items():
  cnt=chg[name,k]
  a0=cnt[False,'Y'];b1=sum(cnt[True,a]for a in ('N','U','blank'))
  a1=a0+cnt[False,'?'];b0=b1+cnt[True,'?']
  assert d['gain']==[a0,a1]and d['loss']==[b1,b0]and d['delta']==[a0-b0,a1-b1]
  assert d['p_at_endpoints']==[exact(a0,b0),exact(a1,b1)]
  assert d['can_exceed_with_p05']==(a1>b1 and exact(a1,b1)<=.05)
  assert d['robust_exceed_with_p05']==(a0>b0 and exact(a0,b0)<=.05)
  checks['compared']+=1
for typ,items in claim['groups'].items():
 a=typ.split('_')
 if typ.startswith('prefix_total'):sub=[k for k,q in cfg.items()if k.startswith('h') and len(q)==int(typ[12:])]
 elif typ.startswith('separate_t'):sub=[k for k,q in cfg.items()if k.startswith('s')and grid[k]['t']==int(typ[10:])]
 else:
  ns={'balanced':[3,4],'all':range(8),'mixed':range(1,7)}[a[1]]
  sub=[k for k,q in cfg.items()if k.startswith('h'if a[0]=='prefix'else's')and len(q)==7 and grid[k]['t']in ns]
 assert len(sub)==items['n'] and sub
 for key,z in items['bounds'].items():
  field={'same':'answer_equal','changed':'draft_changed','dropped':'lost_to_blank','pool_min':'pool_lo','pool_max':'pool_hi','miss':'?','selected_h':'h_selected','selected_t':'t_selected'}
  arr=[tot[q][field[key]] if key in field else extend(balance[q])['out'] if key=='out' else tot[q]['Y']+(tot[q]['?']if key=='chosen_max'else 0) for q in sub]
  assert [min(arr),max(arr)]==z['range'] and Fraction(sum(arr),len(arr))==Fraction(z['uniform'])
 for k,report in items['versus'].items():
  rr=[grid[q]['compared'][k]for q in sub]
  assert min([z['p_at_endpoints'][1]for z in rr if z['delta'][1]>0]or[1])==report['minimum_p_if_gain']
  assert sum(z['can_exceed_with_p05']for z in rr)==report['positive_p05_best'] and sum(z['robust_exceed_with_p05']for z in rr)==report['positive_p05_worst']
  for measure in ('gain','loss'):
   assert [Fraction(sum(z[measure][d]for z in rr),len(rr))for d in (0,1)]==[Fraction(y)for y in report[measure]]
 checks['groups']+=1
print(checks)
record('checks/independent.json',dict(verified=True,counts=checks,source=sha(Path(__file__)),inputs=used,grid=claim['grid']))
