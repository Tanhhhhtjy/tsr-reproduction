from pathlib import Path
from collections import Counter
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def cell(rows,model,k,a):
 total=Counter();cells=Counter();option=Counter();effects={}
 for t in rows:
  if k not in t['policy'][model]:continue
  line=t['policy'][model][k][a];x,y=line['codes']
  v=int(t['votes']['B']=='YY');u=int(t['votes'][k]=='YY')
  h=(x=='SECOND')+(y=='FIRST')
  total['n']+=1;total['B']+=v
  total['full']+=h==2;total['blocked']+=h==1
  total['strict']+=u if h==2 else v
  total['one_times_two']+=h*u+(2-h)*v
  total['single_possible_hits']+=(h==1 and u>v);total['single_possible_errors']+=(h==1 and u<v)
  total['copied_direct']+=line['fallback']
  cells[(x or 'null')+'|'+(y or 'null')]+=1
  option.update((z or 'invalid' for z in (x,y)))
  assert (line['choice']==k)==(h==2)
  if h!=1:continue
  why='invalid' if None in (x,y) else 'neutral' if 'NEITHER' in (x,y) else x
  assert why in ['neutral','invalid','FIRST','SECOND']
  b=effects.setdefault(why,Counter())
  b['n']+=1;b['blocked_good']+=int(u>v);b['blocked_bad']+=int(u<v)
 assert 2*total['strict']-total['one_times_two']==total['single_possible_errors']-total['single_possible_hits']
 assert sum(option.values())==total['n']*2
 return dict(table=total,blocked_reason=effects,issued_labels=option,cross=cells,one_expected=total['one_times_two']/2,strict_minus_one=total['strict']-total['one_times_two']/2)
def run():
 assert hfile(R/'checks/order-scope.sha256')=='21b24cddce49d594a9efb44ae8d902389c86bf850fbd813828cab0048eb948a4'
 s=read(R/'summary.json');assert s['rows']==hfile(R/'rows.json')
 r=read(R/'rows.json');f=read(R/'checks/mechanical-decisions.json')
 rec={g:{a:cell([t for t in r.values() if t['panel']==g],*arm) for a,arm in dict(P=('M1','H','P'),D=('M1','H','D'),SP=('M1','S','P'),SD=('M1','S','D'),FD=('Mf1','H','D'),FP=('Mf1','H','P')).items()} for g in s['panels']}
 for g in rec:
  for a,t in rec[g].items():assert t['table']['strict']==s['panels'][g]['methods'][a]['passed']
 mech={}
 for m,p in f.items():
  idx=Counter()
  for x in p.values():
   want=x['expected']
   for j,k in enumerate(x['codes']):
    expect=('FIRST' if want=='B' else 'SECOND') if not j else ('SECOND' if want=='B' else 'FIRST')
    if not want:expect='NEITHER'
    idx[('equal' if not want else 'unequal')+'_'+('right' if k==expect else k or 'invalid')]+=1
  mech[m]=idx
 out=dict(program=hfile(Path(__file__)),output=hfile(R/'rows.json'),scenarios=rec,mechanical=mech)
 write(R/'checks/order.json',out);print('mechanical',mech)
if __name__=='__main__':run()
