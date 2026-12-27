import sys,hashlib,statistics as st
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
LOCK='df2e283bb9128a23ec09c3ba5f4c95e2a3892762a63c08c4d128b144c93d7c56'
def open_lock():
 a=dct(record(R/'checks/lock.json',LOCK));p=dct(record(R/'checks/matched.json',a['matching']))
 record(R/'src/ledger.py',a['ledger']);record(R/'src/match.py',a['code'])
 for t,s in a['pins'].items():record(P/t,s)
 return p
def outcomes_public(M):
 mix=past('peer','checks/mix-rows')
 assert past('peer','checks/mix-verification')['status']=='PASS'
 slots=defaultdict(dict)
 for e in past('fresh','run/slots'):
  if e['root']in M:slots[e['root']][e['arm'],e['slot']]=e['sha']
 tab={}
 assert len(slots)==len(mix)==459
 for j in past('fresh','run/questions-measured'):
  h=j['h'];t=j['b'];i=j['root'];p=t['choice'];key=None
  assert len(slots[i])==14 and M[i]['kind']==j['kind']
  if p:key=slots[i]['b',p['slot']]
  seen={hsh for (a,k),hsh in slots[i].items() if a=='h'}
  assert bool(h['choice'])==bool(M[i]['m'])
  y,n=map(bool,(t['choose'],h['choose']));tb,hb=t['cover'],h['cover']
  tab[i]=dict(y=y,head=n,original=y if p else n,T_any=tb,H_any=hb,any_good=tb or hb,T_only=tb and not hb,H_only=hb and not tb,missed_T=tb and not y,missed_H=hb and not n,
       extra_T=y and not n,loss_T=n and not y,other_exist=not y and not n and (tb or hb),overlap=key in seen,has_B=bool(p),L=p['chars'] if p else 0,
       B_N=bool(p and p['votes']==['N','N']),B_uncertain=bool(p and p['votes']not in (['N','N'],['Y','Y'])))
 for row in mix:
  e=tab[row['root']]
  assert (row['select14'],row['simple_H'],row['simple_B'])==(e['original'],e['head'],e['y'])
 assert set(tab)==M.keys()
 return tab
def outcomes_link(M):
 L=past('roles','checks/linked');S=past('slots','rows');A=past('draw','checks/units')
 assert set(A)==set(L)==M.keys()and past('draw','checks/independent')['verified']
 assert past('roles','checks/independent')['verified']
 tab={}
 for i,r in L.items():
  assert r['origin']==M[i]['kind']and M[i]['q']==A[i]['Q']
  vv=r['votes'];x=r['d']
  def yes(l):return x[l]['single']=='Y'
  def good(s):return min(y or 0 for y in vv.get(s+'>R',[0,0]))>0
  def reverse(s):return max(y or 0 for y in vv.get(s+'>R',[0,0]))<0
  n=x['R']['single']=='N';h=yes('H');b=yes('B');p=good('B');ph=good('H')
  five={k for k,d in x.items() if k!='R'and d['s']==5 and yes(k)}
  valid={k for k in x if k!='R'and yes(k)}
  tab[i]=dict(y=b and n and p,B=b,H=h,R_good=yes('R'),R_bad=n,R_split=not yes('R')and not n,B_N=x['B']['single']=='N',B_uncertain=x['B']['single']=='U',B_win=p,H_win=ph,
     B_lost=reverse('B'),H_lost=reverse('H'),reverse_any=reverse('B')or reverse('H'),H_usable=ph and h and n,B_but_R_good=b and yes('R'),strong_possible_known=n and any(good(s)for s in five),H_or_B=n and ((p and b)or(ph and h)),have5=bool(five),have=bool(valid),neither=not(h or b),ind_H=A[i]['M1']['ok'],ind_T=A[i]['Mf1']['ok'],overlap=r['ids']['B']in {u['answer'] for u in S[i]['H']},has_B=True,L=x['B']['L'])
 return tab
def calc(d,high,low,z):
 plus=sum(d[h][z]and not d[l][z]for h,l in zip(high,low))
 minus=sum(not d[h][z]and d[l][z]for h,l in zip(high,low))
 both=sum(d[h][z]and d[l][z]for h,l in zip(high,low))
 m=plus+minus;n=len(high)
 p=F(sum(math.comb(m,k)for k in range(plus,m+1)),2**m)
 return dict(n=n,upper=plus+both,lower=minus+both,both=both,none=n-both-m,up=plus,down=minus,
  extra=plus-minus,versus_random=float(F(plus-minus,2)),rate_gap=(plus-minus)/n if n else None,tail=str(p),p=float(p),positive=plus>minus and p<=F(1,20))
def groups(tab,info,pairs):
 hi=[u[0]for u in pairs];lo=[u[1]for u in pairs]
 z=[k for k in next(iter(tab.values()))if k!='L']
 assert all(type(d[k])is bool for d in tab.values()for k in z)
 out=dict(n=len(pairs),count={k:calc(tab,hi,lo,k)for k in z},strata=Counter(info[i]['kind']for i in hi))
 if hi:
  for k,fn in [('self_overlap',lambda i:float(F(info[i]['score']))),('H_chars',lambda i:float(F(info[i]['length']))),('B_chars',lambda i:tab[i]['L'])]:
   out[k]=dict(high_mean=st.mean(map(fn,hi)),low_mean=st.mean(map(fn,lo)),mean_abs_gap=st.mean(abs(fn(h)-fn(l))for h,l in pairs),median_abs_gap=st.median(abs(fn(h)-fn(l))for h,l in pairs))
 return out
def endpoints(plan,tab):
 info=plan['metadata'];pairs=plan['pairs']
 assert len(pairs)*2+len(plan['out'])==len(tab)
 def subtotal(idx):
  return dict(n=len(idx),count={k:sum(tab[i][k] for i in idx)for k in next(iter(tab.values()))if k!='L'})
 def clear(i):
  x=tab[i]
  return x['has_B'] and not x['overlap']
 def strict(u):
  a,b=u
  return clear(a)and clear(b) and (tab[a]['L']-1)//500==(tab[b]['L']-1)//500
 return dict(full=subtotal(tab.keys()),out=subtotal(plan['out'].keys()),reason=plan['counts'],main=groups(tab,info,pairs),
   holder=groups(tab,info,[z for z in pairs if all(clear(i)for i in z)]),length=groups(tab,info,[z for z in pairs if strict(z)]),
   subsets={label:groups(tab,info,[z for z in pairs if info[z[0]]['kind']==label])for label in sorted({m['kind']for m in info.values()})})
def decision(m):
 f=m['public']['main']['count']['y']['positive'];l=m['linked']['main']['count']['y']['positive']
 return ('NO_JOINT_SUPPORT','PAIR_ONLY','DEMONSTRATION_ONLY','REVIEW_ONLY')[int(f)*2+int(l)]
if __name__=='__main__':
 p=open_lock()
 d={'public':outcomes_public(p['public']['metadata']),'linked':outcomes_link(p['linked']['metadata'])}
 out={k:endpoints(p[k],v)for k,v in d.items()}
 route=decision(out)
 print(write('summary.json',dict(outcomes=write('checks/endpoints.json',d),inputs=pins,samples=out,route=route,program=sha(Path(__file__)))))
 print(route)
 for k,r in out.items():
  print(k,r['main']['count']['y'])
  print('all',r['full']['count'])
  print('split',[(z,v['upper'],v['lower']) for z,v in r['main']['count'].items()])
