"""Fixed reporting only. This reads the frozen score seals, never opens a model or changes a decision."""
import sys,pathlib,itertools
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from readout import *
from fractions import Fraction
from scipy.stats import rankdata
RANGE=E/'dream-selection-limits-20261227'
orig[RANGE]='641af945cd763e67e43c7fdbc0ab1ff27186a418d136f962e318f9fd8e449e59'
arms={'native':'s','similarity':'w'}
rel=('BH','HR','BR')
def certified(positions,codes,eps):
 raw=[];states={}
 for k,x in positions.items():
  z=[]
  for t,n in zip(['pass_q','fail_q'],[0,1]):
   gap=x['gap'][n];prob=x[t]['Z']
   # lower bound on Z computed by reducing group logits and increasing others
   lb=prob/(prob+math.exp(2*eps)*(1-prob))
   hi=prob/(prob+math.exp(-2*eps)*(1-prob))
   assert 0<=lb<=prob+1e-14 and prob-1e-14<=hi<=1
   a=x[t]['first']
   certain=(gap>2*eps and bool(a) and lb>=.5)
   fail=(gap>2*eps and not a)or hi<.5
   z.append('readable'if certain else'not_readable'if fail else'possible_change')
  states[k]='readable' if z.count('readable')==2 else 'not_readable'if 'not_readable'in z else 'possible_change'
  raw.extend(z)
 return states,dict(items=dict(collections.Counter(states.values())),individual=dict(collections.Counter(raw)))
def margins(data,ts,codes,centered,eps):
 state,counts=certified(ts,codes,eps);sec={}
 for k,f in arms.items():
  diff=4*eps if f=='s'else 2*eps*float(np.abs(centered).mean())
  out={}
  for e in rel:
   log=[]
   for d in data:
    a,b=(d['key'][k]for k in e)
    title=d['metric'][k]['dec'][e]
    invalid=title=='!'
    close=abs(ts[a][f]-ts[b][f])<=diff
    uncertain='possible_change'in (state[a],state[b])
    known=d['win'][e]!='?'
    sure=not invalid and not uncertain and not close
    log.append(dict(n=True,known=known,invalid=invalid,valid=not invalid,
          robust_decision=sure,stable_correct=sure and title==d['win'][e],
          within_margin=close and not invalid,validity_sensitive=uncertain and not invalid,known_and_robust=sure and known,
          potential_perturbation=not invalid and not sure,known_and_sensitive=known and not invalid and not sure))
   out[e]={key:sum(int(v[key])for v in log)for key in log[0]}
  sec[k]=dict(max_gap_change=diff,by_pair=out)
 return dict(eps=eps,coverage=counts,methods=sec)
def group_scores(data,ts):
 g={}
 for c in ('B','H','R','M0','M1'):
  u='R'if c.startswith('M')else c
  rows=[(ts[r['key'][u]],r['grade'][u],r['length'][u])for r in data if c==u or r['origin']==c]
  valid=[r for r in rows if r[0]['valid']]
  g[c]=dict(n=len(rows),valid=len(valid))
  for method,f in arms.items():
   y,n=[[z[0][f]for z in valid if z[1]==t]for t in 'YN']
   pairs=[(a>b)-(a<b)for a,b in itertools.product(y,n)]
   auc=(1+sum(pairs)/len(pairs))/2 if pairs else None
   X=[r[0][f]for r in valid];Y=[r[2]for r in valid]
   rho=float(np.corrcoef(rankdata(X),rankdata(Y))[0,1])if len(set(X))>1 and len(set(Y))>1 else None
   g[c][method]=dict(positive=len(y),negative=len(n),unsettled=len(valid)-len(y)-len(n),
      higher=pairs.count(1),ties=pairs.count(0),lower=pairs.count(-1),auc=auc,rho_characters=rho,
      quantiles=np.quantile(X,[0,.25,.5,.75,1]).tolist()if X else None)
 return g
def cuts(r,e):
 a,b=e
 diff=abs(r['length'][a]-r['length'][b])
 yield 'all';yield r['origin']
 if diff<=100:yield 'within_100'
 if diff==0:yield 'equal'
 if r['win'][e]=='?':yield 'unsettled'
 else:
  w=r['win'][e]
  l=r['length'][w];other=r['length'][a if w==b else b]
  yield 'long_wins'if l>other else'short_wins'if l<other else'equal_wins'
 if e=='BH':yield ('neither_ok','one_ok','both_ok')[r['eligible']]
def slices(data):
 def stat(rows,e):
  out=dict(n=len(rows),known=sum(r['win'][e]!='?'for r in rows))
  for k in arms:
   a=[(r,r['metric'][k]['dec'][e])for r in rows]
   out[k]=dict(correct=sum(u==r['win'][e]for r,u in a),invalid=sum(u=='!'for r,u in a),tie=sum(u=='='for r,u in a),
      longer=sum(u in e and r['length'][u]>min(r['length'][j]for j in e)for r,u in a),
      shorter=sum(u in e and r['length'][u]<max(r['length'][j]for j in e)for r,u in a),
      among_known=sum(u in e and r['win'][e]!='?'for r,u in a),left=sum(u==e[0]for r,u in a),right=sum(u==e[1]for r,u in a))
  p=collections.Counter()
  for r in rows:
   x,y=[r['metric'][k]['dec'][e]for k in arms];z=r['win'][e]
   if x in e and y in e:
    p['strict_both']+=1
    if x!=y:
     p['different']+=1;p['native_right'if x==z else'similarity_right'if y==z else'no_consensus']+=1
    else:p['same']+=1
  out['overlap']={k:p[k]for k in ['different','strict_both','same','native_right','similarity_right','no_consensus']}
  return out
 out={}
 for e in rel:
  g=collections.defaultdict(list)
  for r in data:
   for nm in cuts(r,e):g[nm].append(r)
  out[e]={k:stat(v,e)for k,v in g.items()}
 return out
def ceiling(data):
 old_bounds=old(RANGE,'checks/cells.json');earlier=old(RANGE,'checks/rows.json')
 assert set(data)==set(earlier)
 out={}
 for key in ['B','H','native','similarity','long','short']:
  decisions={i:r['metric'][key]['actual']for i,r in data.items()}
  cnt={c:sum(s=='H' and data[i]['win']['BH']==c for i,s in decisions.items())for c in 'HB?'}
  vals={};tab=collections.Counter()
  for name,b in old_bounds.items():
   n=sum(earlier[i][v][name]for i,v in decisions.items())
   lo,hi=[b['B']+sum(b['sums'][s][num][j]for s,num in cnt.items())for j in range(2)]
   assert lo<=n<=hi
   vals[name]=dict(number=n,matched_min=lo,matched_max=hi,before=b['B'],
    plus=sum(earlier[i][v][name]>earlier[i]['B'][name]for i,v in decisions.items()),
    minus=sum(earlier[i][v][name]<earlier[i]['B'][name]for i,v in decisions.items()))
  for i,s in decisions.items():
   if s=='B':continue
   r=data[i];m=r['win']['BH']
   b=earlier[i]['B'];h=earlier[i]['H'];net=h['qualified']-b['qualified']
   tab['gained'if m=='H'else'lost'if m=='B'else'unknown','qualified',net]+=1
   for k in ('supported','opposite','loses_R'):tab['gained'if m=='H'else'lost'if m=='B'else'unknown',k,h[k]-b[k]]+=1
  trans={x:{s:[tab[x,s,d]for d in (-1,0,1)]for s in ('qualified','supported','opposite','loses_R')}for x in ['gained','lost','unknown']}
  out[key]=dict(gained=cnt['H'],lost=cnt['B'],unknown=cnt['?'],ledger=vals,cells=trans)
 return out
def main():
 protocol();bind(A/'PRECISION.md','4c7e827961981aff293909410946d3cc1b83eb4017c0eb2c1e330d76f562bc38')
 z=read('checks/result.json');assert read('checks/independent.json')['verified']
 assert z['rows']==sha(R/'checks/rows.json') and z['scored']==sha(R/'checks/score-seal.json')
 rr=read('checks/rows.json');data=list(rr.values())
 ts=read('checks/readouts.json');w,codes=reference()
 centered=w-w.mean(axis=1,keepdims=True)
 for i,x in ts.items():
  q=np.load(R/'raw/F'/(i+'.npy'),allow_pickle=False).astype('d')
  x['gap']=np.diff(np.partition(q,-2,axis=1)[:,-2:],axis=1).flatten().tolist()
 pos=read('checks/F-binding.json')['witness']
 worst=max(read('checks/'+k+'-witness.json')['delta']for k in pos)
 stress={name:margins(data,ts,codes,centered,s)for s,name in [(worst,'as_observed'),(.005,'predeclared')]}
 details=dict(consistency=stress,matrix=slices(data),absolute=group_scores(data,ts),usefulness=ceiling(rr),
  witness=max(read('checks/'+k+'-witness.json')['delta_L']for k in pos),
  on_raw=sha(R/'checks/readouts.json'),source=sha(Path(__file__)),limits=orig[RANGE],decision=sha(A/'PRECISION.md'))
 print(save('checks/sensitivity.json',details))
if __name__=='__main__':main()
