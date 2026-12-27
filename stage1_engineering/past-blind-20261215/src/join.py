from pathlib import Path
import json,sys,collections,os,statistics,datetime
sys.path.insert(0,str(Path(__file__).resolve().parent))
from packcheck import check,R,save,get,pin
def classify(x,y):
 if 'X' in (x,y):return 'excluded'
 if 'U' in (x,y):return 'uncertain'
 if not x and not y:return 'both_tie'
 if not x or not y:return 'one_tie'
 if x*y<0:return 'split'
 return ('plus' if x>0 else 'minus')+('_clear' if x==y and abs(x)==2 else '_narrow' if x==y else '_mixed')
def signs(r,s):
 return r[s]['verdict']
def analyze(rows):
 safe=[r for r in rows if not r['risk']]
 tau=dict(denominator=len(rows),safe=len(safe),exclusions=len(rows)-len(safe))
 for k in ('P0','P1'):
  ct=collections.Counter(signs(g,k) for g in safe)
  both=lambda r:r[k]['verdict'].startswith(('plus','minus'))
  dp=lambda r:1 if signs(r,k).startswith('plus') else -1
  tau[k]=dict(votes=ct,chosen=sum(v for nm,v in ct.items() if nm.startswith('plus')),alt=sum(v for nm,v in ct.items() if nm.startswith('minus')),clear_chosen=ct['plus_clear'],clear_alt=ct['minus_clear'],close=sum(g[k]['close'] for g in safe),agreed_longer=sum(both(g) and dp(g)*g[k]['dL']>0 for g in safe),agreed_shorter=sum(both(g) and dp(g)*g[k]['dL']<0 for g in safe),agreed_same_length=sum(both(g) and g[k]['dL']==0 for g in safe),median_length_diff=statistics.median([g[k]['dL'] for g in safe]) if safe else None,side_by_side=collections.Counter(g[k]['pattern'] for g in safe))
 tau['joint']=collections.Counter(signs(r,'P0')+'|'+signs(r,'P1') for r in safe)
 tau['clear_old_and_close_new']=collections.Counter(signs(r,'P1') for r in safe if signs(r,'P0')=='plus_clear' and r['P1']['close'])
 tau['clear_old_and_definite_new']=sum(signs(r,'P0')=='plus_clear' and signs(r,'P1') in ['plus_clear','minus_clear'] for r in safe)
 tau['both_chosen']=sum(signs(r,'P0').startswith('plus') and signs(r,'P1').startswith('plus') for r in safe)
 return tau
def main():
 os.umask(0o077);seats=['sun','cloud','rain','mist']
 assert all((R/'review'/s/'receipt.json').is_file() for s in seats),'all must be sealed first'
 assert check()==get(R/'checks/packs.json')
 meta=get(R/'protocol.json')
 allvotes={};receipts={}
 for seat in seats:
  d=R/'review'/seat;rec=get(d/'receipt.json')
  assert rec['n']==50 and rec['complete'] and rec['packet']==meta['packets'][seat]['sha256'] and rec['votes']==pin(d/'votes.json')==pin(d/'progress.json')
  tickets=get(d/'votes.json')
  assert set(tickets)=={t['id'] for t in get(d/'packet.json')} and set(tickets).isdisjoint(allvotes)
  for uid,(code,reason) in tickets.items():
   assert code in ['L1','L2','R1','R2','T','U','X'] and 3<=len(reason)<=210
   allvotes[uid]=code
  receipts[seat]=rec
 assert len(allvotes)==200
 save(R/'checks/receipts.json',receipts)
 grouped=collections.defaultdict(dict)
 for seat,m in get(R/'private/map.json').items():
  for uid,item in m.items():
   v=allvotes[uid];pos=item['chosen'][0].upper()
   grade=0 if v=='T' else v if v in ('X','U') else int(v[1])*(1 if v[0]==pos else -1)
   g=grouped[item['i'],item['opp']];assert pos not in g;g[pos]=(grade,v[0])
 old=get(R.parent/'past-endpoints-20261215/row-hashes.json')
 panel=[]
 for r in old:
  if r['chain']!='ours' or r['tag']!='4o' or (str(r['idx']),'P0') not in grouped:continue
  i=str(r['idx']);a,b=[r['obs'][k]['reading'] for k in ['P0','P1']]
  easy=a['W']>.80
  near=easy and abs(b['W'])<.10
  groups=['full']
  if near:groups.append('target')
  if near and (b['p_fwd']-.5)*(b['p_rev']-.5)<0:groups.append('switch')
  if easy and b['W']<=-.10:groups.append('reversed')
  if easy and b['W']>.80:groups.append('positive_control')
  if easy and .10<=b['W']<=.60:groups.append('old_band')
  q=dict(idx=int(i),groups=groups,risk=False)
  for k in ('P0','P1'):
   (x,l),(y,h)=[grouped[i,k][t] for t in ['L','R']]
   cat=classify(x,y)
   if cat=='excluded':q['risk']=True
   q[k]=dict(chosen_on_left=x,chosen_on_right=y,verdict=cat,pattern=l+h,close=all(z in [-1,0,1] for z in [x,y]),dL=r['obs'][k]['dL'])
  panel.append(q)
 subset={label:analyze([r for r in panel if label in r['groups']]) for label in ['full','target','switch','reversed','positive_control','old_band']}
 assert [v['denominator'] for v in subset.values()]==[50,13,12,9,9,8]
 save(R/'rows.json',panel)
 save(R/'results.json',dict(breakdown=subset,protocol=pin(R/'protocol.json'),rows_hash=pin(R/'rows.json'),receipts_hash=pin(R/'checks/receipts.json'),source=pin(Path(__file__)),unit='question',gpu_seconds=0,training=0,api=0,reviewer_family='same-family blind AI',route='DIAGNOSTIC_ONLY'))
 for k,m in subset.items():
  print(k,m['safe'],m['P0']['votes'],m['P1']['votes'],m['clear_old_and_close_new'])
if __name__=='__main__':main()

