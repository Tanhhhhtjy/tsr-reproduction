"""What may be skipped in a fixed cache if only one selected text is needed? No model evaluation."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from math import comb
d=get('checks/paired-slots.json')
assert f(R/'checks/paired-slots.json')==get('checks/binding.json')['rows']
keep={z['root'] for z in d}
g=load(F,'run/slots.json');j=load(F,'run/scores.json')
units={v['root'] for v in g if v['root'] in keep};assert units==keep
score={v['key']:v for v in j if v['root'] in keep}
assert all(v['score'] is not None and 0<=v['score']<=5 for v in score.values())
pre=load(F,'run/order.json')
rule=load(F,'src/eligibility.py').decode()
assert "first=max(valid,key=lambda k:scores[k])" in rule
timeline={}
for x in g:
 if x['root'] in keep:
  timeline[x['root'],x['arm'],x['slot']]=(1,x['tokens'],int(x['excluded']==None),0 if x['excluded'] else score[x['key']]['tokens'])
def counts(t):
 return {k:sum(p[j] for p in t) for j,k in enumerate(['drafts','draft_out','ratings','rating_out'])}
keys=['first','waves','all']
budget={'first':[1,2,3,4,5,6,7],'waves':[1,2,4,7],'all':[7]}
def count(z,a):
 w=z[a]['slots'];base=[v for v in w if v['grade']]
 maximum=max([v['score'] for v in base],default=None)
 choice=next((v for v in base if v['score']==maximum),None)
 assert (choice['key'] if choice else None)==pre[z['root']][a]['first']
 assert maximum is None or maximum==5
 res={}
 for k in keys:
  for t in budget[k]:
   chosen=next((v for v in w[:t] if v['grade'] and v['score']==5),None)
   if chosen is not None or t==7:break
  assert chosen==choice and (t==7 or chosen['score']==5)
  data=[timeline[z['root'],a,i] for i in range(t)]
  res[k]=counts(data)
 res['slot']=choice['slot'] if choice else None
 res['win']=int(bool(choice and choice['grade']=='Y'))
 return res
rows=[{'root':z['root'],**{a:count(z,a) for a in 'hb'}} for z in d]
def sumup(rows):
 out={k:dict(Counter(sum_units(rows,k))) for k in keys}
 for k in keys:
  p=out[k]
  p['outputs']=p['draft_out']+p['rating_out']
 for k in ['first','waves']:
  out[k]['savings']={t:[out['all'][t]-out[k][t],1-out[k][t]/out['all'][t]] for t in out['all']}
 out['n']=len(rows);out['wins']=sum(r['win'] for r in rows);out['ordered_slot']=Counter(str(r['slot']) for r in rows)
 return out
def sum_units(rr,k):
 return {m:sum(r[k][m] for r in rr) for m in rr[0][k]}
def contingency(q):
 xy=Counter(str(r['h']['win'])+str(r['b']['win']) for r in q)
 a,b=xy['01'],xy['10']
 return dict(n=len(q),cells=xy,two_sided=min(1,2*sum(comb(a+b,i)for i in range(min(a,b)+1))/2**(a+b)))
report={name:sumup([r[a] for r in rows for a in name]) for name in ('h','b','hb')}
mat={label:contingency([r for r in rows if label=='all' or (label=='joint0')==(r['h']['slot']==r['b']['slot']==0)]) for label in ('all','joint0','rest')}
assert (report['h']['wins'],report['b']['wins'])==(178,190)
assert report['hb']['all']['drafts']==6426 and report['hb']['all']['ratings']==5592
out=dict(code=f(Path(__file__)),sources=sources,plan=f(A/'COST.md'),bounds=budget,results=report,first_test=mat,rows=save('checks/early-rows.json',rows,False))
save('checks/early.json',out)
for k,r in report.items():print(k,'0-based picks',r['ordered_slot'],r['wins'],'successful firsts',r['all'],r['first'])
print(mat)

