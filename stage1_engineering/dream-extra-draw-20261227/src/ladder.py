import sys,itertools
from pathlib import Path
from collections import Counter
from math import comb
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import R,G,sha,dct,write
s=dct(R/'summary.json'); rows=dct(R/'checks/units.json')
assert sha(R/'checks/units.json')==s['rows'] and dct(R/'checks/independent.json')['verified']
def compute(qs,strict):
 result=[]
 for k in range(8):
  f=comb(7,k);tot=Counter();exact=Counter()
  for r in qs:
   h=r['H'];g=sum(i['ok']for i in h);denied={i['hash']for i in h+r['B']if i['eligible']}if strict else set()
   for e in [r['M1'],r['Mf1']]:
    assert not e['ok'] or all(i['ok']for i in h+r['B']if i['hash']==e['hash'])
   for subset in itertools.combinations(range(7),k):
    stock=[v for j,v in enumerate(h)if j in subset]
    if any(v['ok']for v in stock):continue
    m=[r[c]['ok'] and r[c]['hash'] not in denied|{v['hash']for v in stock}for c in ['M1','Mf1']]
    tot['vacant']+=1;tot['one_more_H']+=sum(v['ok']for j,v in enumerate(h)if j not in subset)
    for t,v in zip(['now','future','oracle_one'],[*m,any(m)]):tot[t]+=int(v)
   vacant=comb(7-g,k)
   exact['vacant']+=vacant;exact['one_more_H']+=g*vacant
   one,two=[r[c]['ok']and r[c]['hash']not in denied for c in ['M1','Mf1']]
   exact['now']+=vacant*one;exact['future']+=vacant*two;exact['oracle_one']+=vacant*(one or two)
  assert exact==tot
  p=dict(k=k,comb=f,n=len(qs),raw=dict(tot))
  for key in tot:
   den=f*((7-k) if key=='one_more_H' else 1)
   p[key]=tot[key]/den if den else None
  p['covered']=len(qs)-p['vacant'];result.append(p)
 for x,y in zip(result,result[1:]):
  assert abs(x['covered']+x['one_more_H']-y['covered'])<1e-9
 return result
def unresolved(qs):
 cnt=Counter()
 for r in qs:
  if any(x['ok']for x in r['H']):continue
  z=any(x['eligible']and x['code']!='NN'for x in r['H'])
  cnt['uncertain_H'if z else 'no_YY_or_split_H']+=1
  for c in ('M1','Mf1'):
   a=r[c];old={t['hash']for t in r['H']if t['eligible']}
   label='failure_valid_NN' if a['votes']=='NN' else 'pass'if a['ok']else 'split'
   if not a['eligible']:label='ineligible'
   assert a['hash'] not in old or not a['ok']
   cnt[c+'_'+label]+=1
   if not z:cnt[c+'_definite_H_'+label]+=1
 return cnt
out={}
for group,qs in [('all',list(rows.values())),('R_NN',[t for t in rows.values()if t['R']=='NN'])]:
 out[group]=dict(held=compute(qs,False),exclude_seen=compute(qs,True),unknowns=unresolved(qs))
out.update(pre=sha(G/'LADDER.md'),input=sha(R/'checks/units.json'),code=sha(Path(__file__)))
print(write('checks/depth.json',out))
for z in out['all']['held']:print(z['k'],*[None if z[t] is None else round(z[t],3) for t in ('covered','one_more_H','now','future','oracle_one')])
print(out['all']['unknowns']);print(out['R_NN']['unknowns'])
