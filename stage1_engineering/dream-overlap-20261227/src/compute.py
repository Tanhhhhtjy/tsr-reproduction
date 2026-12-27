from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
L='870ecd2467286c05ab3eb8fc3c3a55011b4ec142d5468326044626084f8af591'
def overlap(h,t,a,b):
 n=min(h,t);assert 0<=a<=h and 0<=b<=t and n>0
 pa,qa=max(0,n-h+a),min(n,a);pb,qb=max(0,n-t+b),min(n,b)
 return dict(links=n,arcs=h*t,lower=pb-qa,upper=qb-pa,
   gain_min=max(0,n-a-(t-b)),gain_max=min(n,h-a,b),loss_min=max(0,n-b-(h-a)),loss_max=min(n,t-b,a),
   expected420=int(420*n*(F(b,t)-F(a,h))),gain_cross=(h-a)*b,loss_cross=(t-b)*a)
def agg(rows):
 return {k:sum(x[k]for x in rows)for k in rows[0]} if rows else {}
def measure():
 z=dct(record(R/'checks/layout.json',L))['by'];touch=past('roles','checks/linked');old=past('raw','rows');kk=past('roles','checks/recovered')
 u=past('extra','checks/units');reference=past('choice','checks/rows')
 assert set(z)==set(touch)==set(kk)==set(u)==set(reference)
 roots={}
 for k,y in z.items():
  p=touch[k];s=kk[k];by={val:i for i,val in p['ids'].items()};assert len(by)==len(p['ids'])
  assert all((i in s['Y'])==(d['vote']=='YY')and(i in s['N'])==(d['vote']=='NN')for i,d in p['d'].items())
  assert p['ids']['R'] not in {code for arm in y.values()for code,c in arm.values()}
  lead={a:next(iter(y[a].values())) for a in 'HB'}
  assert all(h[0]==p['ids'][a]==old[k]['selected'+a]for a,h in lead.items())
  sure=lambda lab:lab in s['Y']and 'R'in s['N']and lab+'>R'in s['wins']
  orig={h[1]for h in lead.values()}
  picked={a:dict(single=int(a in s['Y']),strict=int(sure(a)),win=int(a+'>'+('H'if a=='B'else'B')in s['wins']))for a in 'HB'}
  assert reference[k]['win']['BH']==next((a for a in 'HB'if picked[a]['win']),'?')
  detailed={};heads=defaultdict(lambda:dict(H=[],B=[]));win={};a0=set();a1=set();a2=set()
  for a,x in y.items():
   seen=set();t=Counter(total=0,yes=0,tri=0)
   for slot,(h,c)in x.items():
    i=by[h];row=p['d'][i]
    assert row['s']==5 and a in row['where']and u[k][a][int(slot)]['eligible'] and u[k][a][int(slot)]['code']==row['vote']
    ok=int(i in s['Y']);tri=int(sure(i))
    heads[c][a].append(ok)
    if tri:
     if i in win:assert win[i]==c
     win[i]=c
     a0.add(i)
     if c not in orig:a1.add(i)
     if c not in seen:a2.add(i)
    seen.add(c)
    t.update(dict(total=1,yes=ok,tri=tri))
   detailed[a]=dict(t)
  scores=[]
  for c,g in sorted(heads.items()):
   a,b=g['H'],g['B']
   if not a or not b:continue
   v=overlap(len(a),len(b),sum(a),sum(b))
   scores.append(dict(hash=c,inputs=[len(a),len(b),sum(a),sum(b)],stats=v))
  may=not a0.intersection('BH')
  aux=dict(strict=len(a0),distinct=len(a1),early=len(a2),orig=int(not may),any=int(bool(a0)),own=int(bool(a2)),more=int(may and bool(a0)),
     repeats=int(may and len(a1)<len(a0)),off=int(may and bool(a1)),earlier=int(may and bool(a2)),all_same=int(may and bool(a0)and not a1))
  roots[k]=dict(origin=p['origin'],full=not (old[k]['cut']or old[k]['early_match']),starts=scores,ts=detailed,first=picked,same=len(orig)==1,aux=aux)
 return roots
def out(A):
 vv=list(A);z=[q['stats']for r in vv for q in r['starts']]
 q=agg(z)
 hits={}
 for m,arr in [('same',[a for a in vv if a['same']]),('diff',[a for a in vv if not a['same']]),('all',vv)]:
  w=dict(n=len(arr))
  for key in ('single','strict','win'):
   ct=Counter(''.join(str(r['first'][name][key])for name in 'HB')for r in arr)
   w[key]={k:ct[k]for k in ('00','01','10','11')}
  hits[m]=w
 ranges=Counter()
 for r in vv:
  subs=r['starts']
  v=agg([s['stats']for s in subs])
  if not v:continue
  tag=('plus' if v['lower']>0 else 'minus' if v['upper']<0 else 'fixed_equal'if v['lower']==v['upper']==0 else 'unfixed')
  ranges[tag]+=1
 return dict(n=len(vv),links=q,common_groups=len(z),common_questions=sum(bool(v['starts'])for v in vv),cells={a:agg([r['ts'][a]for r in vv])for a in 'HB'},certainty=ranges,first=hits,extra=agg([r['aux']for r in vv]))
if __name__=='__main__':
 w=measure()
 D={'all':out(w.values()),'full':out(v for v in w.values()if v['full'])}
 for suffix in sorted({v['origin']for v in w.values()}):D['R_'+suffix]=out(v for v in w.values()if v['origin']==suffix)
 assert D['all']['extra']['orig']==30 and D['all']['extra']['more']==20
 rows=write('checks/roots.json',dict(inputs=pins,by=w,plan=L,code=sha(Path(__file__))))
 print(write('summary.json',dict(stats=D,rows=rows,plan=L,worker=sha(Path(__file__)),pairs='B minus H, tied legal only',unseen=0)))
 print(D['all'])
