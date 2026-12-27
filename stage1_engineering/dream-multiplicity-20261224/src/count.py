"""Sensitivity of the multiplicity of qualifying alternatives under hash exchangeability."""
from pathlib import Path
import json,hashlib,os,sys,collections
from fractions import Fraction
R=Path(__file__).resolve().parents[1]
E=R.parent; P=E.parent
pin='05cffb9b0368ef62684a1fea2ebb968a099433e217a4e1e998febf0c1c75d5f0'
q=E/'dream-queue-20261223'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(n,x):
 p=R/'checks'/(n+'.json')
 b=(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()
 if p.exists():assert p.read_bytes()==b
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(b)
 return sha(p)
def verify():
 assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
 assert sha(P/'analysis'/R.name/'DECISION.md')==pin
 assert sha(q/'SHA256SUMS')=='fdb2650430f02fd19ac447501e18abfc8a11a558dafb1362e641fe8983701049'
 files={str(Path(l[66:])):l[:64]for l in (q/'SHA256SUMS').read_text().splitlines()}
 for k in ['checks/decks.json','checks/binding.json','checks/recount.json','src/bind.py']:
  assert files[k]==sha(q/k)
 a=read(q/'checks/binding.json');assert a['verified']and a['decks']==files['checks/decks.json']=='1f114519438288ab235a05329619b01f855bd103886b25ded8a6ffc632432f87'
 b=read(q/'checks/decks.json')
 assert len(b)==len({x['hash']for x in b})==459
 out={}
 for name in ['H','T']:
  side=[x[name]for x in b]
  for v in side:
   flags=v['flags'];j=v['first_ok'];n=v['n']
   assert set(flags)<={0,1,2}and len(flags)<=n<=7 and 2 not in flags[:-1]
   assert (j==len(flags) and j and flags[-1]==2)or (j==0 and len(flags)==n and 2 not in flags)
  assert sum(v['n']for v in side)==a['counts'][name+'_available']
  assert sum(v['first_ok']>0 for v in side)==a['counts'][name+'_approved']
  out[name]=[dict(key=x['hash'],r=x[name]['n']-1,j=x[name]['first_ok']-1,uniform=x[name]['all5'])for x in b if x[name]['first_ok']>1]
 assert list(map(len,out.values()))==[133,100]
 return out
def tail(vals,m,t):
 # Probability of >=m successes. Each integer polynomial (b*(r-1)+a*x) / (a+b*(r-1)).
 if m<1:return Fraction(1)
 if m>len(vals):return Fraction(0)
 x,y=t;z=[1]
 for r in vals:
  a=(r-1)*y
  z=[u*a+v*x for u,v in zip(z+[0],[0]+z)]
 return Fraction(sum(z[m:]),sum(z))
def record(p):return [p.numerator,p.denominator]
def invert(rows,gamma):
 rs=sorted(z['r']for z in rows);n=len(rows);ones=rs.count(1)
 lead=sum(z['j']==1 for z in rows)
 trail=sum(z['j']==z['r'] for z in rows)
 def sign(d,side):
  if side=='multi':
   return tail(rs[:n-d],lead-d,gamma)
  return tail(rs[:d],trail,gamma)
 out={}
 for k,first,last in [('multi',0,n-ones),('single',ones,n)]:
  lo=first;hi=last
  while lo<hi:
   m=(lo+hi)//2
   if sign(m,k)>Fraction(1,80):hi=m
   else:lo=m+1
  assert sign(lo,k)>Fraction(1,80)
  if lo>first:assert sign(lo-1,k)<=Fraction(1,80)
  out[k]=dict(lower=lo,first_possible=first,p_first=record(sign(first,k)),p_at=record(sign(lo,k)),p_before=record(sign(lo-1,k))if lo>first else None)
 out['multi_ci']=[out['multi']['lower'],n-out['single']['lower']]
 out['single_ci']=[out['single']['lower'],n-out['multi']['lower']]
 out['p_all_single']=float(sign(0,'multi'))
 return out
def describe(rows):
 hist=collections.Counter((x['r'],x['j'])for x in rows)
 n=len(rows)
 assert all(1<=j<=r<=6 for r,j in hist)
 buttons=[dict(r=r,positions=[hist[r,i]for i in range(1,r+1)])for r in range(1,7)]
 supply=sum(x['r']for x in rows)
 covered=sum(x['r']for x in rows if x['j']==1)
 single=sum(x['r']for x in rows if x['j']==x['r'])
 sure=sum(x['r']==x['j']for x in rows)
 left=sum(x['r']-x['j']for x in rows)
 return dict(hist=buttons,n=n,tail_n=supply,seen=supply-left,unseen=left,max_more_votes=2*left,
    lead=sum(x['j']==1 for x in rows),last=sure,
    hard=dict(good=[n,n+left],single=[sure,n],multiple=[0,n-sure]),
    estimates=dict(good=covered,share=covered/supply,single=single,multiple=n-single),mean_lead_all_single=float(sum(Fraction(1,x['r'])for x in rows)))
def main():
 data=verify()
 out={}
 for name,rows in data.items():
  out[name]=dict(overall=describe(rows),all5=describe([x for x in rows if x['uniform']]),
    stress={str(x/y):invert(rows,(x,y))for x,y in [(1,1),(3,2),(2,1)]})
 print('rows',save('rows',data))
 print('result',save('results',out))
 for k,d in out.items():
  print(k,d['overall'])
  print('all-5 only',d['all5'])
  print({h:[v['multi_ci'],v['p_all_single']]for h,v in d['stress'].items()})
if __name__=='__main__':main()
