"""Descriptive audit after unblinding. Does not select answers or infer a preference."""
import sys
from pathlib import Path
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main():
 r=read(R/'rows.json');a=read(T/'rows.json')
 assert len(r)==140 and hfile(R/'rows.json')==read(R/'summary.json')['row_hash']
 groups=defaultdict(Counter);topics={};labels=Counter();direction=Counter()
 for i,x in sorted(r.items(),key=lambda z:int(z[0])):
  pool=[(arm,t) for arm in 'BH' for t in x[arm] if t['reason']=='eligible' and t['score']==5]
  sel=pool[0][1]
  assert (pool[0][0],sel['prior_key'],sel['votes'])==('B','B',a[i]['votes']['B'])
  assert all(0<t['L']<=2500 for _,t in pool)
  answers={(arm,t['normalized']):t['L']-sel['L'] for arm,t in pool if t['votes']=='YY'}
  if sel['votes']=='YY' or not answers:continue
  assert sel['normalized'] not in {t for arm,t in answers}
  neg=a[i]['votes'].get('R')
  arm=''.join(sorted({arm for arm,t in answers}))
  category='B' if 'B' in arm else 'H'
  assert category in ['B','H']
  gaps=list(answers.values())
  nset={t:z for (arm,t),z in answers.items()}
  closest=min(map(abs,gaps))
  b=sel['votes']
  labels[b]+=1
  direction[('all_longer' if min(gaps)>0 else 'all_shorter' if max(gaps)<0 else 'overlap')]+=1
  f=dict(n=1,has_B=int('B' in arm),has_H=int('H' in arm),both=int(arm=='BH'),h_selected=int(a[i]['votes']['H']=='YY'),B_NN=int(b=='NN'),R_NN=int(neg=='NN'),B_and_R_NN=int(b==neg=='NN'),min_abs_100=int(closest<=100),min_abs_20pct=int(5*closest<=sel['L']),same_or_shorter=int(min(gaps)<=0),strictly_shorter=int(min(gaps)<0),max_increase_100=int(min(gaps)<=100),B_same_or_shorter=int(any(p=='B' and d<=0 for (p,_),d in answers.items())),unique=len(nset),single=int(len(nset)==1))
  topics[i]=dict(available=arm,B=b,Rv=neg,nearest_gap=closest,min_delta=min(gaps),max_delta=max(gaps),delta_size=sel['L'],stats=f)
  for group in ['all','has_B' if category=='B' else 'needs_H','only_'+arm if len(arm)==1 else 'both','negative_'+('unknown' if neg not in ('YY','NN') else neg),'original_'+('NN' if b=='NN' else 'unconfirmed')]:
   groups[group].update(f)
 assert len(topics)==41 and groups['has_B']['n']==29 and groups['needs_H']['n']==12
 assert groups['all']['R_NN']==31 and groups['all']['h_selected']==13 and sum(labels.values())==41
 out=R/'checks/opportunity-by-topic.json';write(out,topics)
 info=dict(program=hfile(__file__),G=hfile(R/'rows.json'),J=hfile(T/'rows.json'),by_topic=hfile(out),posthoc=True,delta='alternate length minus incumbent B length, Unicode characters',pct20='abs(delta) <= length(B)/5',group_overlap=True,groups=groups,incumbent_vote=labels,length=direction)
 write(R/'checks/opportunity.json',info);print(groups['all'],labels,direction)
if __name__=='__main__':main()
