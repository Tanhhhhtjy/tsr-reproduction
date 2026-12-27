"""Frozen paired comparisons and descriptive analyses. Unit is a prompt, not an answer or a vote."""
from pathlib import Path
import sys,math,collections,functools,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
from readout import *
from adjudicated import links,REL
from postseal import paths
from fractions import Fraction
ARMS=['B','H','native','similarity','long','short']
PRIMARY=['B','native']
@functools.lru_cache(None)
def exact_interval(n,g,l):
 """Percentile from the exact bootstrap multinomial, including all ties. No Monte Carlo."""
 if not n:return None
 assert g+l<=n
 a=[1]
 for _ in range(n):
  z=[0]*(len(a)+2)
  for k,p in enumerate(a):
   z[k]+=p*l;z[k+1]+=p*(n-g-l);z[k+2]+=p*g
  a=z
 den=n**n
 assert sum(a)==den
 c=0;r=[]
 for j,p in enumerate(a):
  c+=p
  while len(r)<2 and c*40 >= (1,39)[len(r)]*den:r.append((j-n)/n)
 return r
def change(x,y):
 assert len(x)==len(y)
 n=len(x)
 kept,g,l,neither=[sum(a==i and b==j for a,b in zip(x,y))for i,j in [(1,1),(0,1),(1,0),(0,0)]]
 assert n==g+l+kept+neither
 return dict(n=n,before=kept+l,after=kept+g,kept=kept,gained=g,lost=l,net=g-l,neither=neither,p=upper(g,l),delta=(g-l)/n if n else None,boot95=exact_interval(n,g,l))
def count(x,seq):
 v=collections.Counter(x);assert not set(v)-set(seq)
 return {k:v[k]for k in seq}
def choose(left,right,valid,score):
 return ('!' if not(valid[left] and valid[right])else left if score[left]>score[right]else right if score[left]<score[right] else '=')
def decorate(r,scores):
 sv={c:scores[r['key'][c]]for c in 'BHR'}
 v={c:bool(t['valid'])for c,t in sv.items()}
 out=dict(**r,ok=v,complete=all(v.values()),eligible=sum(g=='Y'for c,g in r['grade'].items()if c!='R'),metric={})
 for m in ARMS:
  if m in ('B','H'):dec=dict(BH=m,HR='H',BR='B')
  else:
   if m in ['long','short']:
    a,b={c:True for c in 'BHR'},{c:n*(1 if m=='long'else -1)for c,n in r['length'].items()}
   else:
    a,b=v,{c:t['w'if m=='similarity'else 's']for c,t in sv.items()}
   dec={e:choose(*e,a,b)for e in REL}
  actual=dec['BH'] if dec['BH'] in 'BH'else 'B'
  endpoint=actual+'R'
  out['metric'][m]=dict(dec=dec,actual=actual,accepted=r['grade'][actual]=='Y',as_pair=r['win'][endpoint],
    qualified_pair=r['grade'][actual]=='Y'and r['grade']['R']=='N'and r['win'][endpoint]==actual)
 return out
def assess(pts):
 detail={}
 for method in ARMS:
  v=[r['metric'][method]for r in pts]
  d=[j['dec']['BH']for j in v];picked=[j['actual']for j in v]
  classify=[r['grade'][p]for r,p in zip(pts,picked)]
  known=[(r['win']['BH'],v[j]) for j,r in enumerate(pts)if r['win']['BH']!='?']
  good=sum(y==x['dec']['BH']for y,x in known)
  by_keep=sum(y==x['actual']for y,x in known)
  arr=count([x['as_pair'] for x in v],'HBR?')
  detail[method]=dict(calls=count(d,'BH!='),correct=good,fallback_correct=by_keep,accepted=count(classify,'YNU'),
    pair=dict(exemplar=arr['H']+arr['B'],rejected=arr['R'],undecided=arr['?'],exemplar_Y_rejected_N_and_wins=sum(z['qualified_pair']for z in v)),
    credit_all=sum(r['win']['BH']==x['dec']['BH']for r,x in zip(pts,v)),
    fallback_B=picked.count('B'))
 stable=[r for r in pts if r['win']['BH']!='?']
 changes={}
 for alt in ['similarity','native','H','long','short']:
  changes[alt]={}
  for ref in ['B','native','H']:
   if ref==alt:continue
   def column(rows,fn):
    return change(*[[fn(r,r['metric'][m])for r in rows]for m in [ref,alt]])
   def win(r,v):return v['actual']==r['win']['BH']
   gains=column(stable,lambda r,v:v['dec']['BH']==r['win']['BH'])
   retain=column(stable,win)
   unrated=sum(r['metric'][ref]['actual']!=r['metric'][alt]['actual'] and r['win']['BH']=='?'for r in pts)
   losses=column(pts,lambda r,v:v['accepted'])
   changes[alt][ref]=dict(strict=gains,actual=retain,qual=losses,switched_unknown=unrated,
     possible_delta_on_full=[retain['net']-unrated,retain['net']+unrated])
 return dict(n=len(pts),winners=count((r['win']['BH']for r in pts),'BH?'),known=len(stable),arms=detail,paired=changes)
def watch(pts,method,e):
 c=e[0]
 t=[r for r in pts if r['metric'][method]['dec'][e]=='R']
 w=lambda ll:count([r['win'][e]for r in ll],e+'?')
 n=w(pts);alerts=w(t)
 settled=[r for r in pts if r['win'][e]!='?']
 reversal=change([r['win'][e]==c for r in settled],[r['win'][e]==('R' if r['metric'][method]['dec'][e]=='R'else c)for r in settled])
 assert reversal['gained']==alerts['R'] and reversal['lost']==alerts[c]
 return dict(n=len(pts),total=n,called=len(t),found=alerts['R'],false_alarm=alerts[c],unknown=alerts['?'],
     unresolved=sum(r['metric'][method]['dec'][e]in '!=' for r in pts),correct_if_swapped=reversal)
def dedup(pts,method):
 p=collections.Counter();mix=collections.Counter()
 for r in pts:
  true,alarm=[],[]
  for e in ['HR','BR']:
   y=r['win'][e];a=r['metric'][method]['dec'][e]=='R'
   true.append(y=='R');alarm.append(a)
   if a:
    p['hits'if y=='R'else 'unknown'if y=='?'else 'false']+=1
  g=sum(t and a for t,a in zip(true,alarm));bad=any(a and r['win'][e]==e[0]for a,e in zip(alarm,('HR','BR')))
  mix[str(sum(true))+'_'+str(g)]+=1
  p['targets']+=any(true);p['double']+=all(true)
  p['calls_unique']+=any(alarm);p['hit_unique']+=g>=1;p['all_true_found']+=any(true)and g==sum(true)
  p['false_unique']+=bad;p['also_false']+=g>=1 and bad
  p['both_hit']+=g==2;p['when_both_true_hit_either']+=all(true)and g>=1
 return dict(n=len(pts),**{k:p[k]for k in 'hits false unknown targets double calls_unique hit_unique all_true_found false_unique also_false both_hit when_both_true_hit_either'.split()},targets_by_recovered=dict(mix))
def report(pts):
 subsets=dict(all=lambda r:True,all_readable=lambda r:r['complete'],both_ok=lambda r:r['eligible']==2,one_ok=lambda r:r['eligible']==1,
  neither_ok=lambda r:r['eligible']==0,one_yes_one_no=lambda r:{r['grade'][k]for k in 'BH'}=={'Y','N'},
  both_no=lambda r:all(r['grade'][k]=='N'for k in 'BH'),no_consensus=lambda r:r['win']['BH']=='?',
  strong=lambda r:r['strong']['BH'],other_clear=lambda r: r['win']['BH']!='?' and not r['strong']['BH'],
  B_longer=lambda r:r['length']['B']>r['length']['H'],H_longer=lambda r:r['length']['B']<r['length']['H'],equal_length=lambda r:r['length']['B']==r['length']['H'],
  M0=lambda r:r['origin']=='M0',M1=lambda r:r['origin']=='M1',H_wins=lambda r:r['win']['BH']=='H',B_wins=lambda r:r['win']['BH']=='B')
 sets={k:[r for r in pts if f(r)]for k,f in subsets.items()}
 results={k:assess(rr)for k,rr in sets.items()}
 risk={}
 for k in ('all','M0','M1','all_readable'):
  risk[k]={m:{'unique':dedup(sets[k],m),**{e:watch(sets[k],m,e)for e in ('HR','BR')}}for m in ('B','native','similarity','long','short')}
 a=results['all'];complete=len(sets['all_readable'])
 valid={e:sum(all(r['ok'][c]for c in e)for r in pts) for e in ['B','H','R','BH','BR','HR','BHR']}
 return dict(result=predicate(complete,*[a['paired']['similarity'][k]['strict']for k in PRIMARY]),coverage=valid,choice=results,watch=risk)
def top14():
 res={'score_v0':old(Q,'checks/baseline.json')}
 for k,p in paths().items():
  old(Q,'src/assess.py',False)
  v=subprocess.run([sys.executable,'-IB',Q/'src/assess.py',R/p,sha(R/p)],check=True,stdout=subprocess.PIPE)
  res[k]=json.loads(v.stdout)
  assert res[k]['input_sha256']==sha(R/p)
 return res
def main():
 protocol();x=read('checks/score-seal.json')
 for k,p in paths().items():assert x['scores'][k]==sha(R/p)
 assert x['raw']==sha(R/'checks/F-seal.json')and x['manifest']==sha(R/'checks/choice-end.json')
 assert x['values']==sha(R/'checks/readouts.json')
 s=read('checks/readouts.json')
 t=links()
 row={i:decorate(z,s)for i,z in t.items()}
 rr=report(list(row.values()));q=top14()
 rec=dict(primary=rr['choice']['all']['paired']['similarity'],coverage=rr['coverage'],result=rr['result'],quota=save('checks/quota.json',q),
  rows=save('checks/rows.json',row),tables=save('checks/measures.json',rr),scored=sha(R/'checks/score-seal.json'),protocol=sha(R/'protocol.json'),
  sources=dict(pins),scripts={n:sha(R/'src'/n)for n in ('postseal.py','adjudicated.py','diagnostic.py')},
  denominator=dict(known=86,unknown=53,total=139,two_ended=278),reference_is_independent_human=False)
 print(rec['result'],rec['coverage'],save('checks/result.json',rec))
if __name__=='__main__':main()
