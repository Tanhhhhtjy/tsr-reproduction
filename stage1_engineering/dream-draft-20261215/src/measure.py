"""Merge AFTER both blind panels are returned. No model dependencies."""
from pathlib import Path
import sys,collections,math,itertools,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def paired(n,g,l):
 assert 0<=g+l<=n and min(g,l)>=0
 hist=[1]
 for _ in range(n):
  temp=[0]*(len(hist)+2)
  for j,m in enumerate(hist):
   temp[j]+=l*m;temp[j+1]+=(n-g-l)*m;temp[j+2]+=g*m
  hist=temp
 assert sum(hist)==n**n
 def pct(u):return (next(i for i,v in enumerate(itertools.accumulate(hist)) if 40*v>=n**n*u)-n)/n
 p=min(1,2*sum(math.comb(g+l,t) for t in range(min(g,l)+1))/2**(g+l))
 return dict(n=n,gain=g,loss=l,net=g-l,pp=100*(g-l)/n if n else None,bootstrap95_pp=[100*pct(x) for x in [1,39]] if n else None,exact_p=p if n else None)
def flags(x,y):
 if 'X' in x:return 'withdraw'
 if not y:return 'ineligible'
 if x=='YY':return 'pass'
 if x=='NN':return 'fail'
 return 'undecided'
def join():
 cfg=protocol();meta=read(R/'checks/pack.json')
 assert hfile(receipt('base'))==meta['source']
 frame=read(R/'private/frame.json');maps=read(R/'private/maps.json')
 assert hfile(R/'private/maps.json')==meta['map_sha']
 checks=[l.split() for l in (R/'logs/returns.txt').read_text().splitlines() if l.strip()]
 assert len(checks)==6 and set(dict(checks))==set(maps)
 seals={};votes=collections.defaultdict(str)
 for panel in cfg['review']['panels']:
  keys=set()
  for seat in panel:
   folder=R/'review'/seat;bind=read(folder/'binding.json');assert bind==meta['bindings'][seat]
   rec=read(folder/'receipt.json');raw=read(folder/'packet.json');v=read(folder/'votes.json')
   assert hfile(folder/'packet.json')==bind['sha256']==rec['packet'] and rec['utc']>meta['sealed_utc'] and rec['complete']
   assert hfile(folder/'votes.json')==rec['votes']==dict(checks)[seat]==hfile(folder/'progress.json')
   assert len(raw)==len(v)==len(maps[seat])==bind['n']==rec['n']==len(set(r['prompt'] for r in raw))
   seals[seat]=rec
   for r in raw:
    assert set(r)=={'id','prompt','answer'}
    uid=maps[seat][r['id']]
    i=next(i for i,d in frame.items() if d['q']==r['prompt'])
    assert digest(i+'\0'+r['answer'].strip())==uid and uid not in keys
    keys.add(uid)
    code,reason=v[r['id']]
    assert code in ['Y','N','U','X'] and 3<=len(reason)<=220
    votes[uid]+=code
  assert keys==set(votes)
 assert len(votes)==meta['n']==177 and set(map(len,votes.values()))=={2}
 write(R/'checks/seals.json',seals)
 rows={};veto={}
 for x in read(receipt('base'))['rows']:
  i=x['id'];a=x['slot'];q=frame[i]
  z=rows.setdefault(i,{k:q[k] for k in ['previous','hard','all14']})
  t=x['text'];uid=digest(i+'\0'+t.strip());ds=votes[uid]
  legal=bool(x['finish']=='stop' and len(t)<=2500 and t.strip())
  if 'X' in ds:veto.setdefault(i,[]).append(uid)
  z[a]=dict(ref=uid,votes=ds,legal=legal,status=flags(ds,legal),qualified=legal and ds=='YY',chars=len(t),finish=x['finish'],tokens=len(x['token_ids']),input_tokens=len(x['prompt_ids']),same_B=t.strip()==q['B'].strip(),same_C=t.strip()==q['C'].strip(),same_negative=digest(t)==read(E/'future-tie-audit-20261215/checks/rows.json')[i]['negative'])
 write(R/'checks/restricted.json',veto)
 for i in rows:rows[i]['withdrawn']=i in veto
 write(R/'rows.json',rows)
 return rows,seals
def conditions(z):
 yield 'all'
 yield z['previous']
 if z['hard']:yield 'hard19'
 if z['all14']:yield 'all14'
 if z['previous'][0]==z['previous'][1]:yield 'same_prior'
def tab(subset):
 n=len(subset);out=dict(n=n,counts={},arm={},transitions=collections.Counter(''.join(x if r[x]['qualified'] else '-' for x in 'ABC') for r in subset),comparisons={})
 for a in 'ABC':
  answers=[r[a] for r in subset]
  count=lambda fn:sum(int(fn(r)) for r in answers)
  out['counts'][a]=count(lambda r:r['qualified'])
  out['arm'][a]=dict(status=collections.Counter(r['status'] for r in answers),ratings=collections.Counter(r['votes'] for r in answers),correct_before_cap=count(lambda r:r['votes']=='YY'),legal=count(lambda r:r['legal']),over=count(lambda r:r['chars']>2500),truncated=count(lambda r:r['finish']!='stop'),copy_selected=count(lambda r:a!='A' and r['same_'+a]),copy_either_qualified=count(lambda r:(r['same_B'] or r['same_C']) and r['qualified']),same_negative=count(lambda r:r['same_negative']),total_output=sum(r['tokens'] for r in answers),total_input=sum(r['input_tokens'] for r in answers),chars_mean=statistics.mean(r['chars'] for r in answers) if n else None)
 for pair in ['CA','CB','BA']:
  a,b=pair
  def comp(fn):
   diff=[int(fn(z[a]))-int(fn(z[b])) for z in subset]
   return paired(n,diff.count(1),diff.count(-1))
  main=comp(lambda r:r['qualified'])
  uncertain=lambda r:r['status']=='undecided'
  main['bounds_net']=[main['net']-sum(uncertain(r[b]) for r in subset),main['net']+sum(uncertain(r[a]) for r in subset)]
  main['sensitivity_net']={k:comp(fn)['net'] for k,fn in dict(panel1=lambda r:r['votes'][0]=='Y' and r['legal'],panel2=lambda r:r['votes'][1]=='Y' and r['legal'],no_cap=lambda r:r['votes']=='YY' and r['finish']=='stop',no_exact_copy=lambda r:r['qualified'] and not r['same_B'] and not r['same_C'],any_Y=lambda r:r['legal'] and 'Y' in r['votes'],different_negative=lambda r:r['qualified'] and not r['same_negative']).items()}
  out['comparisons'][pair]=main
 return out
def main():
 rows,seals=join()
 active={i:v for i,v in rows.items() if not v['withdrawn']}
 fields=['all','YY','YN','NY','NN','hard19','all14','same_prior']
 groups={k:tab([r for r in active.values() if k in set(conditions(r))]) for k in fields}
 compare=groups['all']['comparisons']
 both=all(compare[k]['net']>0 for k in ('CA','CB'))
 strong=both and all(compare[k]['bootstrap95_pp'][0]>0 and groups['NN']['comparisons'][k]['net']>0 for k in ('CA','CB'))
 both_read=all(compare[k]['net']>0 for k in ('CA','BA'))
 route='C_SIGNAL_FOR_REVIEW' if strong else 'BOTH_ABOVE_A_DESCRIPTIVE' if both_read else 'C_LEADS_DESCRIPTIVE' if both else 'NO_C_LEAD'
 d=dict(route=route,both_reads_above_A=both_read,C_above_both=both,history_signal=strong,scope='selected development questions only; no training or external evaluations',protocol=hfile(R/'protocol.json'),raw=hfile(receipt('base')),rows=hfile(R/'rows.json'),n=len(rows),withdrawn=sorted(set(rows)-set(active)),votes=sum(z['n'] for z in seals.values()),panels=2,reviewers=len(seals),review_independence='same-family',cost=read(R/'resource-ledger.json'),cohorts=groups)
 write(R/'summary.json',d)
 print(route)
 for k,z in groups.items():print(k,z['n'],z['counts'],{p:r['net'] for p,r in z['comparisons'].items()})
if __name__=='__main__':main()
