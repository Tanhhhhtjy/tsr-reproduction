"""Partial identification conditional on two matched seven-draw prefixes. Read no candidate text."""
import os,sys,pathlib,hashlib,json,collections,math,itertools
from fractions import Fraction
R=pathlib.Path(__file__).resolve().parents[1]
P=R.parents[1]
A=P/'analysis'/R.name
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def save(f,x):
 b=(json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
 f=R/f
 if f.exists():assert f.read_bytes()==b
 else:
  assert not (R/'SHA256SUMS').exists()
  with f.open('xb')as w:w.write(b)
 return sha(f)
pins={}
def get(d,n,m):
 root=R.parent/('dream-'+d);h=root/'SHA256SUMS'
 assert sha(h)==m
 matches=[line[:64]for line in h.read_text().splitlines()if str(pathlib.Path(line[66:]))==n]
 f=root/n
 assert matches==[sha(f)]
 for x in (h,f):pins[str(x.relative_to(P))]=sha(x)
 return json.loads(f.read_bytes())
def mark(rows):
 # '1' hits, '0' also includes undecided, '-' a true absence.
 table=collections.Counter()
 for h,t in rows:
  table['both'if h and t else 'gain'if t else 'loss'if h else 'neither']+=1
 g,l=table['gain'],table['loss']
 tt=g+l
 p=min(Fraction(1),Fraction(2*sum(math.comb(tt,i)for i in range(min(g,l)+1)),1<<tt))
 return dict(table,H=l+table['both'],T=g+table['both'],delta=g-l,exact=str(p),p2=float(p))
def bounds(cases):
 cnt=collections.Counter(tuple(sorted(d.items()))for d in cases)
 return dict(completions=len(cases),distinct=len(cnt),
             extrema={k:[min(z[k]for z in cases),max(z[k]for z in cases)]for k in ('H','T','delta','gain','loss','p2')},
             cells=[dict(multiplicity=n,**dict(x))for x,n in sorted(cnt.items())])
def run():
 spec=sha(A/'DECISION.md')
 assert spec=='8e02a5845a05d875d1937152877c685a236a27018ebde8ebef33760f29767340'
 hist=get('dispatch-20261223','checks/choices.json','64dcafc7fa9b7336673178578b69bf16d13b9a1dd2a9a4576f4503857e351c2a')
 votes=get('fresh-20261216','run/votes.json','b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa')
 assert len(hist['rows'])==459 and hist['positions']['h7t0']==list(range(7,14))and hist['positions']['h0t7']==list(range(7))
 rows=[];counts=collections.Counter()
 for rid,r in hist['rows'].items():
  D=r['deck'];assert len(D)==14
  q={}
  for arm,a in [('H',7),('T',0)]:
   vals=[(j,cell['s'])for j,cell in enumerate(D[a:a+7])if cell['s']!=None]
   assert all(0<=s<=5 for _,s in vals)
   wins=[j for j,s in vals if s==5]
   assert bool(vals)==bool(wins)
   i=wins[0] if wins else None
   key='h7t0'if arm=='H'else'h0t7'
   assert (i+a if wins else -1)==r['index'][hist['allocations'].index(key)]
   if i!=None:
    assert D[i+a]['id'] in votes
    y=int(votes[D[i+a]['id']]==['Y','Y'])
   else:y=None
   good=any(votes.get(D[a+j]['id'])==['Y','Y']for j,s in vals)
   if not good:assert all(D[a+j]['id'] in votes for j,s in vals)
   assert y!=1 or good
   q[arm]=y;q[arm+'any']=int(good)
   counts[arm+'_eligible']+=len(vals)
   counts[arm+'_no_offer']+=int(i==None)
  assert q['H']!=None or q['T']==None
  rows.append(q)
 missing_H=[i for i,x in enumerate(rows)if x['H']==None]
 missing_T=[i for i,x in enumerate(rows)if x['T']==None]
 assert set(missing_H)<=set(missing_T) and len(missing_T)<=14
 def f(t,x):return x if t==None else t
 def h(r):return f(r['H'],0)
 def t(r):return f(r['T'],0)
 def mix(r):return f(r['T'],h(r))
 def rev(r):return f(r['H'],t(r))
 base=mark([(h(r),t(r))for r in rows])
 normal=mark([(h(r),mix(r))for r in rows])
 low=mark([(h(r),rev(r))for r in rows])
 unknown_H=[];symmetric=[]
 # No probabilities over completions. One bit means the unknown later group actually supplied an approved first choice.
 for bits in itertools.product((0,1),repeat=len(missing_H)):
  ext=dict(zip(missing_H,bits))
  unknown_H.append(mark([(f(r['H'],ext.get(i,0)),mix(r))for i,r in enumerate(rows)]))
 for bits in itertools.product((0,1),repeat=len(missing_T)):
  ext=dict(zip(missing_T,bits))
  symmetric.append(mark([(f(r['H'],ext.get(i,0)),f(r['T'],ext.get(i,0)))for i,r in enumerate(rows)]))
 # Compute paired support if two unrelated tails were used as an additional worst-case bound.
 free=[]
 for bits in itertools.product((0,1),repeat=len(missing_H)+len(missing_T)):
  hh=dict(zip(missing_H,bits));tt=dict(zip(missing_T,bits[len(missing_H):]))
  free.append(mark([(f(r['H'],hh.get(i,0)),f(r['T'],tt.get(i,0)))for i,r in enumerate(rows)]))
 a=mark([(r['Hany'],r['Tany']) for r in rows])
 no_good=a['gain']+a['neither']
 coverage=dict(seven=a,same_extension=[-a['loss'],a['gain']],original_union=len(rows)-a['neither'],unseen_push_needed=no_good,
            append_H_first_H_coverage=[a['H'],459],tie_if_rescued=a['gain'],strictly_surpass_if_rescued=a['gain']+1,
            opportunity_delta=[-a['neither'],a['gain']],H_tail_slots_max=7*no_good,H_tail_slots_saved=7*a['H'])
 interest=sum(1 for i in missing_T if h(rows[i]))
 out=dict(status='ARCHIVE_CONDITIONAL_BOUNDS',spec=spec,source=sha(pathlib.Path(__file__)),inputs=pins,
  totals=dict(counts,n=459,missing_both=len(set(missing_T)&set(missing_H)),good_H_when_T_absent=interest,affected_after_common_append=len(missing_T)-len(missing_H)),
  initial=base,historical=normal,put_T_last=low,observed_vs_appended_H=bounds(unknown_H),identical_tail=bounds(symmetric),unrestricted_tail_sensitivity=bounds(free),
  scope='same approved fixed archive, no changes to earlier scores, no tie priority to later drafts, no new safety attrition, no generation or quality inference',coverage=coverage,
  resource=dict(training=0,read_new_text=0,inference=0,gpu_seconds=0,review=0,api=0))
 print(save('results.json',out))
 print(counts,normal,low)
 for k in ('observed_vs_appended_H','identical_tail','unrestricted_tail_sensitivity'):print(k,out[k]['extrema'])
 print(coverage)
if __name__=='__main__':run()
