"""Set-valued count of observable directions. Never choose a treatment from the labels."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def mark(row,i,j):
 p,n=row['d'][i],row['d'][j]
 assert i!=j
 orig=(i in ('H','B')and j=='R')
 under=p['L']<=2500
 if not under:return set()
 ans={'unrestricted'}
 if orig:ans.update(['HB_R',i+'_R'])
 if i in ('H','B')and j in ('H','B'):ans.add('HB_peer')
 if i=='R'and j in ('H','B'):ans.add('R_HB')
 if {i,j}<={'B','H','R'}:
  ans.add('trio')
  if i!='R':ans.add('trio_keep')
 if all(a=='R'or'H'in row['d'][a]['where']for a in (i,j)):ans.add('unrestricted_H')
 if p['s']!=5:return ans
 assert i!='R' and n['s']<=5
 ans.add('5_any')
 if n['s']<5:ans.update(('5_lower','allow_new_neg'))
 if j=='R'or'H'in n['where']:
  ans.add('allow_tied')
  if n['s']<5:ans.add('actual_origin')
  if 'H'in p['where']:
   ans.add('5_any_H')
   if n['s']<5:ans.add('5_lower_H')
 if j=='R':
  ans.add('5_R')
  if 'H'in p['where']:ans.add('5_R_H')
  if 'B'in p['where']:ans.update(('5_R_B','5_R_B_source_priority'))
 return ans
def outcome(row,i,j):
 p,t=row['d'][i],row['d'][j]
 if not (p['single']=='Y' and t['single']=='N'):return 'fail_single'
 z=row['votes'].get(i+'>'+j)
 if z is None:return 'missing'
 if None in z:return 'indeterminate'
 if min(z)>0:return 'win'
 if max(z)<0:return 'loss'
 if max(z)==min(z)==0:return 'tie'
 return 'disagreement'
def register(ids,z):
 g=defaultdict(list)
 for name in edges():g[name]=[]
 for i,j in itertools.permutations(z['d'],2):
  v=outcome(z,i,j);rules=mark(z,i,j)
  if v!='fail_single':
   for name in rules:g[name].append([i,j,v])
 assert set(g)==set(edges())
 def view(alts):
  win=sorted(a+'>'+b for a,b,t in alts if t=='win')
  missing=sorted(a+'>'+b for a,b,t in alts if t=='missing')
  return dict(strict=bool(win),possible=bool(win or missing),single=bool(alts),positive=win,unseen=missing,
   known_without_double=Counter(t for _,_,t in alts if t not in ('win','missing')))
 route={k:view(v)for k,v in g.items()}
 def reason(flag,group):
  if route[flag]['strict']:return 'certified'
  pos=[i for i in group if z['d'][i]['single']=='Y']
  neg=[i for i in group if z['d'][i]['single']=='N']
  if not pos:return 'neither' if not neg else 'no_approved'
  if not neg:return 'no_rejected'
  if all(z['d'][i]['L']>2500 for i in pos):return 'over_cap'
  if route[flag]['possible']:return 'missing_edge'
  return 'all_seen_no_consensus'
 def flip():
  pp=z['d']['R']
  other=[i for i in 'HB' if z['d'][i]['single']=='N']
  valid=pp['single']=='Y' and len(other)>0
  raw=[i for i in other if outcome(z,'R',i)=='win']
  return dict(available=valid,confirmed=bool(raw),too_long=bool(raw) and pp['L']>2500,wrong_both=len(raw)==2,wrong_H='H'in raw,wrong_B='B'in raw)
 high='Y'in [x['single']for key,x in z['d'].items()if key!='R']
 R=z['d']['R']
 return dict(i=ids,origin=z['origin'],clean=z['keep'],R=R['single'],R_len=R['L'],R_score=R['s'],roles=''.join(z['d'][a]['single'] for a in 'BHR'),
  role_detail=flip(),any_Y_among_HB_pools=high,tri_reason=reason('trio','HBR'),full_reason=reason('unrestricted',z['d']),
  single_y=sum(e['single']=='Y' for e in z['d'].values()),single_n=sum(e['single']=='N' for e in z['d'].values()),single_u=sum(e['single']=='U' for e in z['d'].values()),policy=route)
def aggregate(z):
 report={}
 for name in edges():
  a=[v['policy'][name]for v in z]
  undecided=[len(r['unseen']) for r in a if not r['strict']and r['possible']]
  report[name]=dict(confirmed=sum(r['strict']for r in a),upper=sum(r['possible']for r in a),
      both_single=sum(r['single']for r in a),actual_edges=sum(len(r['positive'])for r in a),
      unresolved=len(undecided),unknown_distinct_edges=sum(undecided),
      guaranteed_wrong_or_split=sum(r['single']and not r['possible']for r in a),unknown_per_question=dict(Counter(map(str,undecided))))
 def buckets(*names):
  return Counter(''.join('1' if m['policy'][t]['strict']else '0' for t in names)for m in z)
 def nested(n,d):
  # Both policies see exactly the same candidates on their shared edges.
  # For each question only missing edges unique to the larger policy can raise its advantage.
  c=m=v=0
  for row in z:
   g=row['policy'][n];b=row['policy'][d]
   assert set(g['unseen'])>=set(b['unseen'])and set(g['positive'])>=set(b['positive'])
   c+=g['strict']and not b['strict']
   m+=g['strict']and not b['possible']
   v+=(not b['strict']) and (g['strict'] or bool(set(g['unseen'])-set(b['unseen'])))
  return dict(gain_confirmed=c,gain_bounds=[m,v])
 check=[(k,j) for j,k in zip(choices(),choices()[1:])]+[('5_any','5_R'),('5_R','5_R_H'),('5_R','5_R_B'),('unrestricted','unrestricted_H'),('5_any','5_any_H'),('5_lower','5_lower_H'),('actual_origin','5_R'),('allow_tied','actual_origin'),('allow_new_neg','actual_origin'),('5_any','allow_tied'),('5_any','allow_new_neg'),('unrestricted','trio'),('trio','HB_R'),('5_R_B','B_R')]
 diff={n+' minus '+d:nested(n,d) for n,d in check}
 return dict(n=len(z),policies=report,complements=diff,
   strict_three=buckets('HB_R','HB_peer','R_HB'),trio_diagnosis=Counter(v['tri_reason']for v in z),
   full_diagnosis=Counter(v['full_reason']for v in z),arms=buckets('5_R_H','5_R_B'),
   _original=buckets('H_R','B_R'),single_R=Counter(u['R']for u in z),
   flipped={k:sum(t['role_detail'][k]for t in z)for k in z[0]['role_detail']},
   crowded_R=sum(t['R_len']>2500 for t in z),r_saved_only=sum(t['R']=='Y' and not t['any_Y_among_HB_pools']for t in z),
   no_Y_among_HB_pools=sum(not t['any_Y_among_HB_pools']for t in z),
   all_rejected=sum(not t['single_y']and not t['single_u']for t in z))
def main():
 src=get('checks/linked.json');assert sha(R/'checks/linked.json')==get('checks/binding.json')['joined_sha']
 z=[register(k,src[k]) for k in src]
 assert all(not p['policy']['trio']['unseen'] for p in z)
 res={'all':aggregate(z),'overlap_removed':aggregate([v for v in z if v['clean']])}
 for tag in ('M0','Mi'):res[tag]=aggregate([v for v in z if v['origin']==tag])
 for tag in ('Y','N','U'):res['R_'+tag]=aggregate([v for v in z if v['R']==tag])
 res['diagnosis']={'design':ref('DECISION.md'),'status':'ARCHIVAL_INVENTORY_ONLY','rows_hash':save('checks/roles.json',z),
   'counts':dict(training=0,new_votes=0,generated=0,api=0,gpu_s=0)}
 save('summary.json',res)
 for c in choices()+['trio','HB_peer','R_HB','unrestricted_H','5_R_H','5_R_B','actual_origin','allow_tied']:
  w=res['all']['policies'][c]
  print(c,w['confirmed'],w['upper'],w['both_single'],w['unresolved'],w['unknown_distinct_edges'])
 print('Three-way',res['all']['strict_three'],'difficulty', res['all']['full_diagnosis'])
if __name__=='__main__':main()
