"""Only join after all predictions and lengths are sealed. No supervised estimation."""
from pathlib import Path
import sys,collections,statistics,itertools,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from paired import paired
def split(rows):
 groups={'all':rows,'primary':{i:v for i,v in rows.items() if not v['early_match']},'without_cut':{i:v for i,v in rows.items() if not v['cut']},'clean_no_cut':{i:v for i,v in rows.items() if not v['cut'] and not v['early_match']},'previous_overlap':{i:v for i,v in rows.items() if v['early_match']}}
 return {k:d for k,d in groups.items() if d}
def diagnostics(records):
 bins=collections.defaultdict(list)
 for i,q in records.items():
  tab=collections.defaultdict(list)
  yy=[z for z in q['slots'] if z['mark']=='YY']; nn=[z for z in q['slots'] if z['mark']=='NN']
  for a,b in itertools.product(yy,nn):
   near=abs(a['L']-b['L'])<=100
   equal=a['a']==b['a'];keep=q['selectedH'] not in (a['answer'],b['answer'])
   raw={k:(2 if m>b['values'][k] else 0 if m<b['values'][k] else 1)for k,m in a['values'].items()}
   subsets={'all':True,'same_source':equal,'within_100':near,'same_source_within_100':near and equal,'no_H':keep,'no_H_near_same':keep and near and equal,'good_shorter':a['L']<b['L'],'good_longer':a['L']>b['L']}
   for k,v in subsets.items():
    if v:tab[k].append(raw)
  for k,t in tab.items():
   bins[k].append((len(t),{key:sum(r[key]for r in t)/(2*len(t))for key in t[0]}))
 return {k:dict(n=len(r),pairs=sum(a for a,_ in r),means={m:statistics.mean(v[m]for _,v in r)for m in r[0][1]})for k,r in bins.items()}
def summary(rows):
 n=len(rows);ids=list(rows)
 arms=next(iter(rows.values()))['pick']
 by={};outcome={}
 for a in arms:
  yy=[];length=[];src=collections.Counter();cnt=collections.Counter()
  for i,t in rows.items():
   who=t['pick'][a];s=next(x for x in t['slots'] if x['answer']==who)
   y=int(s['mark']=='YY');nn=int(s['mark']=='NN')
   yy.append(y);length.append(s['L']);src[s['a']]+=1
   b=t['orig']['B'];h=t['orig']['H']
   cnt.update(dict(hit=y,strict_miss=nn,unresolved=1-y-nn,B=int(who==t['selectedB']),H=int(who==t['selectedH']),seen_positive=int(s['seen_positive']),joint=y*int(t['orig'].get('R')=='NN'),gap_recovered=int(y and b!='YY'),incumbent_lost=int(not y and b=='YY'),h_loss=int(not y and h=='YY')))
  outcome[a]=yy
  by[a]=dict(**cnt,sources=src,L=statistics.mean(length),median=statistics.median(length))
 pairs={}
 for a in arms:
  pairs[a+'-B']=paired(outcome[a],outcome['B'])
 for a in ['H','more_likely','long','short','temporary','reverse']:pairs['history-'+a]=paired(outcome['history'],outcome[a])
 bound=sum(any(t['mark']=='YY' for t in z['slots']) for z in rows.values())
 random=math.fsum(sum(x['mark']=='YY' for x in r['slots'])/len(r['slots']) for r in rows.values())
 meet=n>=100 and all(pairs['history-'+j]['directional'] for j in ('B','H','more_likely'))
 gap=sum(z['hist_next_gap']==0 for z in rows.values())
 return dict(n=n,picks=by,pairs=pairs,coverage=bound,uniform=random,exact_ties_distinct=gap,meets=meet,discrimination=diagnostics(rows))
def main():
 c=read(R/'decisions.json');gold=read(G/'rows.json');base=read(J/'rows.json')
 assert set(c)==set(gold)-set(read(O/'checks/withdrawn.json'))
 for i,t in c.items():
  for z in t['slots']:
   raw=gold[i][z['a']][z['slot']]
   assert raw['answer']==z['answer'] and raw['reason']=='eligible' and raw['score']==5 and raw['L']==z['L']
   z['mark']=raw['votes']
  t['orig']={k:y for k,y in base[i]['votes'].items() if k in 'BHR'}
  assert all(next(x for x in t['slots'] if x['answer']==t['selected'+k])['mark']==t['orig'][k] for k in 'BH')
 write(R/'rows.json',c)
 out={k:summary(t) for k,t in split(c).items()};p=out['primary']
 route='HISTORY_DEVELOPMENT_SIGNAL_ONLY' if p['meets'] else 'NO_DEMONSTRATED_HISTORY_LIFT' if p['n']>=100 else 'INCOMPLETE_SUPPORT'
 doc=dict(protocol=hfile(R/'protocol.json'),decisions=hfile(R/'decisions.json'),rows=hfile(R/'rows.json'),route=route,groups=out,training=0,api=0,new_text=0,gpu_seconds=read(R/'resource-ledger.json')['seconds'])
 write(R/'summary.json',doc)
 print('primary',p['n'],{k:z['hit'] for k,z in p['picks'].items()},route)
if __name__=='__main__':main()
