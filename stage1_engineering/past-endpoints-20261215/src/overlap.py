"""Paired, row-level descriptive analysis. No inference, no links to external libraries."""
import sys,json,math,statistics as st,collections as c
from pathlib import Path
R=Path(__file__).resolve().parents[1]
read=lambda f:json.loads((R/f).read_bytes())
def save(fn,x):
 target=R/fn
 s=json.dumps(x,sort_keys=True,indent=1,allow_nan=False)+'\n'
 if target.exists():assert target.read_text()==s
 else:target.write_text(s)
def wci(k,n):
 if not n:return None
 z=1.959963984540054;p=k/n;a=1+z*z/n;b=p+z*z/(2*n);d=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))
 return [(b-d)/a,(b+d)/a]
def cell(r):
 if r['identical']:return 'self'
 w=r['W']
 if w>.8:return 'easy'
 if w>=.1 and w<=.6:return 'band'
 if w>.6:return 'upper'
 if w<=-.1:return 'reverse'
 return 'near'
def order(r):
 if r['identical']:return 'self'
 a,b=r['p_fwd'],r['p_rev']
 if max(abs(a-.5),abs(b-.5))<.05:return 'both_uncertain'
 if min(a,b)<.5<max(a,b):return 'disagree'
 return 'other'
def compare(group,left,right):
 missing,self_dupe,wrong_source,ok=[],[],[],[]
 for row in group:
  x,y=[row['obs'][n] for n in (left,right)]
  if left=='P0' and x['source']!='0':
   wrong_source.append(row['idx']);continue
  if any(t['reading'] is None for t in [x,y]):
   missing.append(row['idx']);continue
  cur=dict(i=row['idx'],old=x['reading'],current=y['reading'],d0=x['dL'],d1=y['dL'])
  if cur['old']['identical'] or cur['current']['identical'] or x['negative']==y['negative']:self_dupe.append(row['idx']);continue
  ok.append(cur)
 old=lambda r:r['old']['W'];now=lambda r:r['current']['W']
 interval=lambda r:old(r)>.8 and abs(now(r))<.1
 flipped=lambda r:old(r)>.8 and now(r)<=-.1
 both_close=lambda r:abs(r['d0'])<=100 and abs(r['d1'])<=100
 both_long=lambda r:max(r['d0'],r['d1'])<=100
 between=lambda r:old(r)>.6 and now(r)<.1
 def summary(rows):
  n=len(rows)
  if not n:return dict(n=0)
  cnt=lambda fun:sum(fun(v) for v in rows)
  k=cnt(interval);strict=[v for v in rows if interval(v)]
  return dict(n=n,old_easy=cnt(lambda r:old(r)>.8),now_near=cnt(lambda r:abs(now(r))<.1),strict=k,strict_Wilson95=wci(k,n),strict_order=c.Counter(order(r['current']) for r in strict),both_orders_old_confident=cnt(lambda r:interval(r) and min(r['old']['p_fwd'],r['old']['p_rev'])>.9),old_easy_current_reversed=cnt(flipped),opposite=cnt(lambda r:now(r)>.8 and abs(old(r))<.1),straddle=cnt(between),close_lengths_strict=cnt(lambda r:interval(r) and both_close(r)),two_onesided_length_strict=cnt(lambda r:interval(r) and both_long(r)),means=[st.mean(map(old,rows)),st.mean(map(now,rows))],mean_dL=[st.mean(q[t] for q in rows) for t in ('d0','d1')],strict_median_dL=[st.median(q[t] for q in strict) if k else None for t in ('d0','d1')],table=c.Counter(cell(r['old'])+'-'+cell(r['current']) for r in rows))
 cases=[r['i'] for r in ok if interval(r)]
 can=lambda z:(.1<=z['reading']['W']<=.6 and z['dL']<=100)
 existing=[r['idx'] for r in group if r['idx'] in cases and any(can(r['obs'][p]) for p in ['P0','P1','P2','P3','P4'])]
 return dict(frame=len(group),outside_old=len(wrong_source),already_band=existing,missing=len(missing),self_or_duplicate=self_dupe,paired=summary(ok),strict_ids=cases,close_lengths=summary([q for q in ok if both_close(q)]),original_length_rule=summary([q for q in ok if both_long(q)]))
def compute(rows):
 groups={}
 for chain in ['ours','collab']:
  for tag in ['4o','mini']:
   group=[r for r in rows if r['chain']==chain and r['tag']==tag]
   assert len(set(r['idx'] for r in group))==len(group)
   z={key:compare(group,*key.split('-')) for key in ['P0-P1','P2-P1','oldmin-P1','oldnear-curnear']}
   z['sources']=c.Counter(t['obs']['P0']['source'] for t in group)
   z['p1self']=sum(t['obs']['P1']['reading']['identical'] for t in group)
   z['p1near']=sum(abs(t['obs']['P1']['reading']['W'])<.1 for t in group)
   z['p1order']=c.Counter(order(t['obs']['P1']['reading']) for t in group if abs(t['obs']['P1']['reading']['W'])<.1)
   z['amb_scores']=sum(t['score_slots']!=[7,7] for t in group)
   z['p0ismin']=sum(t['obs']['P0']['source']=='0' and t['obs']['P0']['negative']==t['obs']['oldmin']['negative'] for t in group)
   z['p2src']=c.Counter(t['obs']['P2']['source'] for t in group)
   z['p1src']=c.Counter(t['obs']['P1']['source'] for t in group)
   z['thirds']={k:sum(any(.1<=r['obs'][p]['reading']['W']<=.6 and (abs(r['obs'][p]['dL'])<=100 if k=='symmetric' else r['obs'][p]['dL']<=100) for p in ['P0','P1','P2','P3','P4']) for r in group) for k in ['symmetric','original']}
   groups[chain+'_'+tag]=z
 return groups
if __name__=='__main__':
 rows=read('row-hashes.json')
 a=compute(rows)
 for x in read('checks/variants.json'):
  g=next(v for v in rows if v['chain']==x['chain'] and v['tag']==x['tag'] and v['idx']==x['idx'])
  g['obs'][x['rule']]['reading']=x['via_cache']
 b=compute(rows)
 save('results.json',a);save('checks/on_disk.json',b)
 for k,z in a.items():
  print(k,'old,oldmin,near,self,close type,existing',z['sources'],z['p0ismin'],z['p1near'],z['p1self'],z['p1order'],z['thirds'])
  for c0 in ['P0-P1','P2-P1','oldmin-P1','oldnear-curnear']:
   u=z[c0]; v=u['paired']
   print(c0,[v.get(x) for x in ['n','old_easy','now_near','strict','old_easy_current_reversed','straddle']],v.get('strict_order'),'equal/len',u['close_lengths']['n'],v.get('close_lengths_strict'),v.get('two_onesided_length_strict'),'prev',len(u['already_band']),'cache',b[k][c0]['paired'].get('strict'))

