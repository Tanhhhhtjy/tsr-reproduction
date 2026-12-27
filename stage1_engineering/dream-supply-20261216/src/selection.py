"""Descriptive fixed-5 selection on subsets, no optimization or new labels."""
from pathlib import Path
import sys,itertools,math,collections,json
from functools import lru_cache
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from coverage import profile
DEN=math.lcm(*range(1,15))
@lru_cache(None)
def draws(m,n):
 return tuple(h+tuple(7+i for i in b) for h in itertools.combinations(range(7),m) for b in itertools.combinations(range(7),n))
def exact_first(bits,good,a,b):
 # H <7; B >=7 first. Count including target, no earlier eligible slot.
 eligible=0;yy=0
 for j in tuple(range(7,14))+tuple(range(7)):
  if not bits[j]:continue
  bef=lambda k:bits[k] and ((k<j and k//7==j//7) or (k>=7 and j<7))
  rem=lambda lo:sum(t!=j and not bef(t) for t in range(lo,lo+7))
  k,l=a-int(j<7),b-int(j>=7)
  if k<0 or l<0:continue
  c=math.comb(rem(0),k)*math.comb(rem(7),l)
  eligible+=c
  yy+=c*good[j]
 return eligible,yy
def describe(row):
 vals=row['H']+row['B']
 legal=[x['reason']=='eligible' and x['score']==5 for x in vals]
 ok=[x.get('votes')=='YY' for x in vals]
 orig=profile(row); top=profile(row,5)
 assert all(next(x for x in row[k] if x['reason']=='eligible' and x['score']==5)['prior_key']==k for k in 'HB')
 obj={}
 for key,sizes in [('H',[(7,0)]),('B',[(0,7)]),('mix',[(3,4),(4,3)]),('both',[(7,7)])]:
  t=collections.Counter()
  for a,b in sizes:
   for subset in draws(a,b):
    z=[j for j in subset if legal[j]]
    t['draws']+=1;t['offered']+=int(any(ok[j] for j in subset))
    if not z:continue
    choose=next((j for j in z if j>=7),z[0])
    t['valid']+=1;t['selected']+=int(ok[choose]);t['B_used']+=int(choose>=7)
    t['top']+=int(any(ok[j] for j in z))
    t['random_units']+=sum(ok[j] for j in z)*(DEN//len(z))
  direct=[exact_first(legal,ok,a,b) for a,b in sizes]
  assert (t['valid'],t['selected'])==tuple(map(sum,zip(*direct)))
  for field,record in [('offered',orig),('top',top)]:
   assert t[field]*2450==record[key]*t['draws']
  assert t['offered']>=t['top']>=t['selected']
  assert t['top']*DEN>=t['random_units']
  if key!='mix':
   m='base' if key!='H' else 'history'
   assert t['selected']==orig[m] and t['valid']==1
  obj[key]=dict(t)
 return obj
def run():
 assert hfile(R/'checks/selection.sha256')=='e1cddfc7ebc1a7d427132cf252ef1366de2e18e1ae48426be9eadcdf04e3ae16'
 assert hfile(R/'rows.json')==read(R/'summary.json')['row_hash']
 table=read(R/'rows.json');out={i:describe(t) for i,t in table.items()};n=len(out)
 roll={};kinds=['H','B','mix','both']
 for k in kinds:
  c=collections.Counter()
  for row in out.values():c.update(row[k])
  d=c['draws']//n
  assert d*n==c['draws'] and d==(2450 if k=='mix' else 1)
  roll[k]=dict(**{f:c[f]/d for f in ('offered','top','selected','valid','B_used')},unavailable=n-c['valid']/d,random_pick=c['random_units']/(d*DEN),loss_below_top=(c['offered']-c['top'])/d,loss_tied=(c['top']-c['selected'])/d)
 delta={k:{f:roll['mix'][f]-roll[k][f] for f in roll[k]} for k in ('H','B')}
 write(R/'checks/selection-by-topic.json',out)
 result=dict(n=n,by_topic=hfile(R/'checks/selection-by-topic.json'),counts=roll,mix_minus=delta,
  units_per_random_count=DEN,per_topic=2450,independent_first_hit_counts=True,historical_alignment=True,program=hfile(Path(__file__)),source=hfile(R/'rows.json'))
 write(R/'checks/selection.json',result)
 print('n',n,'policies',roll)
if __name__=='__main__':run()
