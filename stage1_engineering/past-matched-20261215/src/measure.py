"""All qualitative metrics here. No outcome or score used to choose any candidate."""
from pathlib import Path
import sys,collections,math,statistics,os
sys.path.insert(0,str(Path(__file__).resolve().parent));from select_pool import R,get,store,pin
def label(x,y):
 if 'X' in (x,y):return 'risk'
 if 'U' in (x,y):return 'uncertain'
 if x==0 and y==0:return 'tie'
 if 0 in (x,y):return 'one_tie'
 if x*y<0:return 'split'
 return ('chosen' if x>0 else 'other')+('_slight' if abs(x)==abs(y)==1 else '_clear' if abs(x)==abs(y)==2 else '_mixed')
def exact(n01,n10):
 n=n01+n10
 return min(1.,2*sum(math.comb(n,k) for k in range(min(n01,n10)+1))/2**n)
def measure(r):
 ct=collections.Counter(z['label'] for z in r)
 return dict(n=len(r),labels=ct,primary=ct['chosen_slight'],positive=sum(z['label'].startswith('chosen') for z in r),reversed=sum(z['label'].startswith('other') for z in r),both_tie=ct['tie'],other=ct['uncertain']+ct['one_tie']+ct['split'],avg_length_delta=statistics.mean(v['delta'] for v in r) if r else None,avg_abs_delta=statistics.mean(abs(v['delta']) for v in r) if r else None,chosen_longer=sum(v['delta']>0 for v in r),directional=collections.Counter(z['order'] for z in r))
def compare(data,cap=False):
 v=[]
 for u in data:
  if u['risk']:continue
  retained={k:z for k,z in u['pairs'].items() if (not cap or max(u['L'],u['L']-z['delta'])<=2500)}
  if retained:v.append((u,retained))
 paired=[t for t,p in v if len(p)==2]
 s={}
 for k in 'ab':
  s[k]=measure([z[k] for _,z in v if k in z])
  s[k+'_only']=measure([z[k] for _,z in v if k in z and len(z)==1])
  s[k+'_paired']=measure([u['pairs'][k] for u in paired])
 deployed=[p[t['fixed']] for t,p in v if t['fixed'] in p]
 s['nearest']=measure(deployed)
 s['nearest_source']=collections.Counter(t['fixed'] for t,p in v if t['fixed'] in p)
 s['cross']=collections.Counter(t['pairs']['a']['label']+'|'+t['pairs']['b']['label'] for t in paired)
 s['opportunity']=sum(any(x['label']=='chosen_slight' for x in p.values()) for t,p in v)
 s['at_least_one_positive']=sum(any(x['label'].startswith('chosen') for x in p.values()) for t,p in v)
 s['support']=len(v)
 s['both']=len(paired)
 s['ties_in_length']=sum(abs(t['pairs']['a']['delta'])==abs(t['pairs']['b']['delta']) for t in paired)
 test={}
 for nm,fn in [('slight',lambda v:v=='chosen_slight'),('positive',lambda v:v.startswith('chosen')),('reversed',lambda v:v.startswith('other'))]:
  x=collections.Counter((fn(t['pairs']['a']['label']),fn(t['pairs']['b']['label'])) for t in paired)
  a,b=x[True,False],x[False,True]
  test[nm]=dict(older_only=a,current_only=b,both=x[True,True],neither=x[False,False],p_two_sided=exact(a,b))
 s['paired_test']=test
 return s
def main():
 assert len(list((R/'review').glob('*/receipt.json')))==8
 assert get(R/'checks/inputs.json')['passed']
 d=get(R/'protocol.json');assert pin(R/'protocol.json')==get(R/'freeze.json')['protocol']
 for f,h in d['bindings'].items():assert pin(R/f)==h
 marks={};seals={}
 for seat,pk in d['packets'].items():
  folder=R/'review'/seat;seals[seat]=get(folder/'receipt.json');rec=seals[seat]
  assert rec['complete'] and rec['n']==pk['n'] and rec['votes']==pin(folder/'votes.json')==pin(folder/'progress.json')
  assert rec['packet']==pin(folder/'packet.json')==pk['sha256']
  labels=get(folder/'votes.json');assert set(labels)=={z['id'] for z in get(folder/'packet.json')}
  for uid,(code,reason) in labels.items():
   assert uid not in marks and code in ['X','U','T','L1','L2','R1','R2'] and 3<=len(reason)<=210
   marks[uid]=code
 assert len(marks)==414
 store(R/'checks/seals.json',seals)
 votes=collections.defaultdict(dict)
 for seat,tab in get(R/'private/mapping.json').items():
  for uid,r in tab.items():
   key=r['index'],r['source'];side=r['chosen'][0].upper();v=marks[uid]
   assert side not in votes[key]
   votes[key][side]=((1 if side==v[0] else -1)*int(v[1:]) if len(v)>1 else 0 if v=='T' else v,v[0])
 data=[]
 for i,q in get(R/'checks/ours.json').items():
  if q['panel']=='old':continue
  item=dict(i=int(i),L=q['L'],risk=False,pairs={},fixed=q['nearest'] if q['set']!='none' else None)
  for k in 'ab':
   if not q[k]['qual']:continue
   g=votes[i,k];(a,b),(c,f)=g['L'],g['R']
   if 'X' in (a,c):item['risk']=True
   item['pairs'][k]=dict(left=a,right=c,order=b+f,label=label(a,c),delta=q[k]['delta'])
  data.append(item)
 assert len(data)==200 and sum(len(z['pairs']) for z in data)==207
 store(R/'rows.json',data)
 out=dict(all=compare(data),cap_sensitivity=compare(data,True),n=len(data),risk=[x['i'] for x in data if x['risk']],withheld_pairs=sum(len(x['pairs']) for x in data if x['risk']),orig_coverage=get(R/'coverage.json')['ours']['secondary'],code=pin(Path(__file__)),row_hash=pin(R/'rows.json'),decision='DEVELOPMENT_DIAGNOSTIC',api=0,gpu_seconds=0,training=0)
 store(R/'results.json',out)
 print('verified and aggregated',len(marks),'risk n=',len(out['risk']))
if __name__=='__main__':main()

