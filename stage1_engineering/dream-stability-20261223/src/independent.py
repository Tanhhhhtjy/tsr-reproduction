"""Recompute comparisons and uncertainty, including unknown-label and missing comparisons."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from fractions import Fraction
from functools import lru_cache
import itertools
pinned_protocol()
choices=get('checks/choices.json');methods=get('checks/graded.json');go=get('checks/grade-summary.json');scopes=go['results']
old_rows=old('history','rows.json');s=old('history','summary.json')
assert s['rows']==sha(D/'rows.json') and go['rows_sha']==sha(R/'checks/graded.json')
votes=old('roles','checks/recovered.json');links=old('roles','checks/linked.json')
assert old('roles','checks/vote-audit.json')['derived_hash']==sha(groups['roles'][0]/'checks/recovered.json')
sec=get('checks/secondary.json');pairs=get('checks/pair-rows.json')
assert sec['pairs_sha']==sha(R/'checks/pair-rows.json') and sec['focus_sha']==sha(R/'checks/focus.json')
counter=Counter()
@lru_cache(None)
def report(n,a,b):
 # Grouping by number of discordant items resampled, not recursion over the sum.
 out=Counter()
 for k in range(n+1):
  c=math.comb(n,k)*pow(n-a-b,n-k)
  if not c:continue
  for r in range(k+1):out[2*r-k]+=c*math.comb(k,r)*pow(a,r)*pow(b,k-r)
 assert sum(out.values())==n**n
 dist=[z for z in sorted(out)if out[z]]
 q=[next(t for t in dist if 40*sum(out[z]for z in dist if z<=t)>=v*n**n)for v in [1,39]]
 p=1-sum(math.comb(a+b,i)for i in range(a))/2**(a+b)
 return q,p
def direct(id,choice):
 if id not in votes:return None
 d=votes[id];ref=links[id];alias={a:c for c,a in ref['ids'].items()}[choice]
 z={}
 for side,i,j in [('forward',alias,'R'),('reverse','R',alias)]:
  k=i+'>'+j
  z[side]='no' if i not in d['Y'] or j not in d['N']else 'yes' if k in d['wins']else 'unsupported' if k in d['measured']else 'missing'
 return z
table={}
for i,c in choices.items():
 h=old_rows[i];assert h['prompt']==c['prompt'] and h['selectedH']==c['H'] and h['selectedB']==c['B']
 g={q['answer']:('Y'if q['mark']=='YY'else'N' if q['mark']=='NN'else'U')for q in h['slots']}
 if i in votes:
  for name,digest in links[i]['ids'].items():
   if digest in g:
    assert (g[digest]=='Y')==(name in votes[i]['Y']) and (g[digest]=='N')==(name in votes[i]['N'])
 table[i]=g
 for scope,v in methods[i].items():
  for label,t in v.items():
   want=c['sides'][scope].get(label,c.get(label))
   assert want==t['answer'] and t['grade']==g[want] and t['length']==c['values'][want]['L']
   assert t['pair']==direct(i,want)
   assert t['trained']==any(u['seen_positive']for u in h['slots'] if u['answer']==want)
   counter['policy_entries']+=1
def spread(v):
 return [int(v=='Y'),int(v!='N')]
def rng(t):
 return [int(t=='yes'),int(t in ('yes','missing'))]
def diff(x,y,key):
 if x['answer']==y['answer']:return 0,0
 if key=='grade':a,b=spread(x[key]),spread(y[key])
 else:
  if x['pair']==None:return 0,0
  a,b=rng(x['pair'][key]),rng(y['pair'][key])
 return a[0]-b[1],a[1]-b[0]
for title,m in scopes.items():
 ids=[i for i,c in old_rows.items()if title=='all'or not c['early_match'] and (title=='primary'or not c['cut'])]
 assert len(ids)==m['n']
 for scope,res in m.items():
  if scope=='n':continue
  for k,z in res.items():
   data=[(methods[i][scope]['excess'],methods[i][scope][k])for i in ids]
   assert abs(sum(y['length']for x,y in data)/len(ids)-z['mean_chars'])<1e-9
   assert z['seen_pos']==sum(y['trained']for x,y in data)
   assert Counter(y['grade']for x,y in data)==Counter(z['YNU'])
   a=sum(x['grade']=='Y' and y['grade']!='Y' for x,y in data)
   b=sum(y['grade']=='Y' and x['grade']!='Y' for x,y in data)
   p=z['vs_excess'];ci,pv=report(m['n'],a,b)
   assert (p['gain'],p['loss'],p['net'],p['ci95_net'])==(a,b,a-b,ci)
   assert abs(p['p_one_sided']-pv)<1e-12 and sum(x['answer']!=y['answer']for x,y in data)==p['swapped']
   assert [sum(diff(x,y,'grade')[k] for x,y in data)for k in range(2)]==p['if_U_resolved']
   counter['statistical_comparisons']+=1
   for tag in ('forward','reverse'):
    ok=[y['pair'][tag]for x,y in data if y['pair']!=None]
    assert z[tag]['confirmed']==ok.count('yes') and z[tag]['ceiling']==ok.count('yes')+ok.count('missing') and z[tag]['n']==len(ok)
    assert z[tag]['delta_excess_minus_reference']==[sum(diff(x,y,tag)[k]for x,y in data)for k in range(2)]
    counter['pair_support_ranges']+=1
r=scopes['primary']['full']
for k in ('B','H','short','more_likely'):
 assert r[k]['YNU']['Y']==s['groups']['primary']['picks'][k]['hit']
assert go['route']=='STOP_FIXED_RULE'and not any(go['criteria'].values()) and not go['possible_above_H']
weights=defaultdict(lambda:defaultdict(list));n=Counter()
for i,c in pairs.items():
 row=choices[i]
 assert row['clean']
 pool=defaultdict(list)
 for src in 'HB':
  expected={(x,y)for x,y in itertools.product(set(row['views'][src+'_only']),repeat=2)if table[i][x]=='Y'and table[i][y]=='N'}
  assert len(expected)==len(c[src])and expected=={(e['y'],e['n'])for e in c[src]}
  for x,y in expected:
   f=row['values'];u=f[x];v=f[y]
   delta=u['L']-v['L'];good={k:Fraction(1,2) if u[k]==v[k] else Fraction((u[k]>v[k])==(k in ('more_likely','body')))for k in sec['conditions']['both/all']['rates']}
   tags=['all']+(['near']if abs(delta)<=100 else [])+(['Yshorter']if delta<0 else ['Ylonger']if delta>0 else [])+(['remove_H']if x!=row['H'] and y!=row['H'] else [])
   for key in (src,'both'):
    for tag in tags:pool[key+'/'+tag].append(good)
   counter['directed_pairs']+=1
 for k,values in pool.items():
  n[k]+=len(values)
  for t in values[0]:weights[k][t].append(sum(u[t]for u in values)/len(values))
 for key in ('H','B','both'):
  ll=pool[key+'/Yshorter'];rr=pool[key+'/Ylonger']
  if ll and rr:
   k=key+'/balanced';n[k]+=len(ll)+len(rr)
   for t in ll[0]:weights[k][t].append((weights[key+'/Yshorter'][t][-1]+weights[key+'/Ylonger'][t][-1])/2)
for k,v in sec['conditions'].items():
 assert n[k]==v['pairs']
 for tag,rate in v['rates'].items():
  z=weights[k][tag];assert len(z)==v['n'] and abs(float(sum(z)/len(z))-rate)<1e-12
  counter['slice_rates']+=1
arr=get('checks/focus.json');focal={str(x['root']):x for x in old('peer','checks/local-bound.json')['events']}
oldhit={x['seq']:x['locate']['hit'] for x in old('peer','checks/local.json')['events']}
assert len(arr)==len(focal)==43
for x in arr:
 i=x['i'];f=focal[i];z=choices[i];a,b=[f[k]['answer']for k in 'YN'];bad=z['values'][b]
 assert x['point']==f['focus']['token']and x['old_hit']==oldhit[f['seq']]
 assert x['local_hit']==(f['focus']['token']in range(x['start'],x['end']))and x['start']==bad['start'] and not x['earliest_adjusted']
 assert x['correct']==(min([z['H'],a,b],key=lambda t:z['values'][t]['excess'])==a)
 ways=min(x['point'],bad['n']-bad['width'])-max(0,x['point']+1-bad['width'])+1
 assert ways==x['ways']and x['hit_and_picked']==(x['local_hit']and x['correct'])
 counter['local']+=1
for k,d in sec['local'].items():
 xs=[x for x in arr if k=='all'or x['windows']>1 and (k=='multiple'or not x['cropped'])]
 for f in ('correct','original_ok','random','local_hit','old_hit','hit_and_picked'):
  assert abs(sum(x[f]for x in xs)-d[f])<1e-10
assert counter['directed_pairs']==799
out=dict(verified=True,inputs=used,counts=counter,stats_hash=sha(R/'checks/grade-summary.json'),location_hash=sha(R/'checks/secondary.json'))
save('checks/verified.json',out)
print(counter)
