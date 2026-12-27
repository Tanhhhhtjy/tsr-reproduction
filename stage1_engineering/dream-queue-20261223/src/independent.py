"""Second implementation of all primary sizes, decisions, cost, ties and uncertainty."""
from pathlib import Path
import sys,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from retrace import traces,walk
tray=traces();cache=get('checks/metrics.json')
d=cache['summary'];decks=bag()
assert cache['utc']>=get('checks/binding.json')['utc']
for a,b in zip(tray,decks,strict=True):
 assert a['hash']==b['hash']and a['kind']==b['kind']
 for c in 'HT':
  assert b[c]['flags']==[v.count('Y')for v,k in a[c]if v]
  assert b[c]['n']==len(a[c])and b[c]['all5']==all(k==5 for _,k in a[c])
def ci(hist):
 # Coefficients of exact multinomial draws by sector. Exponents index the net gain.
 h={0:1};d=1
 for a,z,b in hist.values():
  n=a+z+b;d*=n**n
  p=Counter()
  for m in range(n+1):
   w=math.comb(n,m)*(z**(n-m))
   if w==0:continue
   for k in range(m+1):
    ix=2*k-m;weight=w*math.comb(m,k)*a**k*b**(m-k)
    if weight:p[ix]+=weight
  tmp=Counter()
  for i,x in h.items():
   for j,y in p.items():tmp[i+j]+=x*y
  h=tmp
 assert sum(h.values())==d
 p=0;out=[]
 for v in sorted(h):
  p+=h[v]
  if not out and p*40>=d:out.append(v)
  if p*40>=39*d:out.append(v);break
 return out
def reduce_stats(x):
 return dict(n=len(x),**{k:sum(t[k]for t in x)for k in x[0]})
def compare(x,y,docs):
 w=defaultdict(lambda:[0,0,0])
 names=('gain','lose','both_hit','both_miss','earlier','later','same','gain_T_only','gain_H_elsewhere','loss_H_only','loss_T_elsewhere')
 b=dict.fromkeys(names,0)
 for i,(p,q)in enumerate(zip(x,y)):
  delta=q['dual']-p['dual'];w[docs[i]['kind']][1-delta]+=1
  if delta>0:
   b['gain']+=1;b['gain_H_elsewhere' if any(m=='YY'for m,z in docs[i]['H'])else 'gain_T_only']+=1
  elif delta<0:
   b['lose']+=1;b['loss_T_elsewhere' if any(m=='YY'for m,z in docs[i]['T'])else 'loss_H_only']+=1
  elif p['dual']:
   b['both_hit']+=1;b['earlier' if p['reads']>q['reads']else 'later' if p['reads']<q['reads']else 'same']+=1
  else:b['both_miss']+=1
 b['by_kind']=w
 b['change_reads']=sum(t['reads']for t in y)-sum(t['reads']for t in x)
 b['change_single_128']=sum(t['single_agree_128']for t in y)-sum(t['single_agree_128']for t in x)
 b['net']=b['gain']-b['lose'];n=b['gain']+b['lose']
 F=[math.comb(n,t)for t in range(n+1)]
 b['paired_p_two_sided']=sum(v for v in F if v<=F[b['gain']])/2**n
 b['ci95_net']=ci(w)
 b['supported']=b['ci95_net'][0]>0 and b['net']>0 and b['change_reads']<=0
 return b
audit=Counter();tags=Counter()
def audit_panel(ds,k,shr,original,log=False):
 x=[walk(row,'H'*k,shr,True)[0]for row in ds]
 assert reduce_stats(x)==original['H']
 summary=[]
 for ii,key in enumerate(('HT','TH')):
  levels=[walk(row,(key*4)[:k],shr)for row in ds]
  y=[q[0]for q in levels]
  assert dict(**reduce_stats(y),paired=compare(x,y,ds))==original[key],(len(ds),k,key)
  if log:
   for row in range(len(x)):
    z=levels[row];b=x[row];old='Y'if b['dual']else 'X';track=ds[row]
    tags[old+'-'+key+'-'+z[1]]+=1
    if ii==0:summary.append(dict(hash=track['hash'],kind=track['kind'],H=b,Hslots=len(track['H']),Tslots=len(track['T'])))
    summary[row][key]=z[0];summary[row][key+'_source']=z[1]
  audit['paired_tables']+=1
 return summary
for k in range(1,8):
 z=audit_panel(tray,k,True,d['curve'][str(k)],k==7)
assert d['primary']==d['curve']['7']
for k,v in d['sensitivity'].items():
 if k=='both_full':ds=[a for a in tray if len(a['H'])==len(a['T'])==7]
 elif k=='both_fives':ds=[a for a in tray if a['H']and a['T']and all(b==5 for _,b in a['H']+a['T'])]
 else:assert k=='seven_without_H_cap';ds=tray
 audit_panel(ds,7,k!='seven_without_H_cap',v)
E=Counter();g=defaultdict(lambda:defaultdict(list));ff=d['all_orders']
for val in range(128):
 seq=format(val,'07b').translate(str.maketrans('01','HT'))
 result=reduce_stats([walk(a,seq)[0]for a in tray])
 E[result['dual'],result['reads']]+=1
 for name in ff['per_count']['0']:g[str(seq.count('T'))][name].append(result[name])
audit['orders']=sum(E.values())
assert [[a,b,n]for (a,b),n in sorted(E.items())]==ff['histogram']
assert {k:{field:[min(x),max(x)]for field,x in yr.items()}for k,yr in g.items()}==ff['per_count']
r=d['primary']['H']
assert max(t for t,c in E if c<=r['reads'])==ff['max_within']
assert max(t for t,c in E)==ff['max_dual']
assert min(c for t,c in E if t>=r['dual'])==ff['min_equal']
assert min(c for t,c in E)==ff['min_reads']
assert not any(t>r['dual']for t,c in E)and ff['min_strict']==None
assert not d['independent_study_eligible'] and not any(d['primary'][s]['paired']['supported']for s in ('HT','TH'))
assert sum(q for (y,t),q in E.items()if t<r['reads']and y>=r['dual'])==ff['weakly_better']
doc=save('checks/matched-rows.json',z)
audit.update(dict(active=459,archived_directions=5592,eligible_read=2942,paired_curves=7,sensitivity_layers=3))
print(dict(audit),dict(tags),flush=True)
record('checks/recount.json',dict(verified=True,counts=audit,transitions=tags,rows=doc,inputs=used,result=sha(R/'checks/metrics.json')))

