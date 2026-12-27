"""Second path. Does not consult pack keys, mappings or join.py. Recognizes each role by original text hashes."""
import hashlib, json, statistics,collections,itertools,os
from pathlib import Path
os.umask(0o077)
R=Path(__file__).resolve().parents[1]
get=lambda f:json.loads(f.read_bytes())
sha=lambda s:hashlib.sha256(s if type(s)==bytes else s.encode()).hexdigest()
def pin(f):return sha(f.read_bytes())
prot=get(R/'protocol.json');assert get(R/'freeze.json')['protocol']==pin(R/'protocol.json')
src=R.parent/'past-endpoints-20261215/row-hashes.json'
assert pin(src)==prot['source']
orig={x['question']:x for x in get(src) if x['chain']=='ours' and x['tag']=='4o'}
assert len(orig)==100
score=get(R/'results.json')
oldraw=get(R.parents[1]/'tsr-diag-20261109/out/ours_x6_raw.json')['res']['4o']
byid={r['idx']:r for r in get(R/'rows.json')}
assert len(byid)==50
assignments={}
for seat,meta in prot['packets'].items():
 f=R/'review'/seat
 rec=get(f/'receipt.json')
 assert rec['packet']==meta['sha256']==pin(f/'packet.json') and rec['votes']==pin(f/'votes.json') and rec['complete']
 votes=get(f/'votes.json')
 assert len(votes)==50 and len(votes)==rec['n']
 assert rec['votes']==get(R/'checks/reviewer-hashes.json')[seat]
 for rec in get(f/'packet.json'):
  x=orig[sha(rec['question'])];i=x['idx'];assert x['obs']['P0']['source']=='0'
  l,r=[sha(rec[t].strip()) for t in ('left','right')]
  assert (x['positive']==l) != (x['positive']==r)
  ch='L' if x['positive']==l else 'R'
  alt=r if ch=='L' else l
  k,=[u for u in ('P0','P1') if x['obs'][u]['negative']==alt]
  vote=votes[rec['id']][0]
  out=(1 if ch==vote[0] else -1)*int(vote[-1]) if len(vote)==2 else {'U':'U','T':0,'X':'X'}[vote]
  assert (i,k,ch) not in assignments
  assert out==byid[i][k]['chosen_on_'+('left' if ch=='L' else 'right')]
  assignments[i,k,ch]=out
assert len(assignments)==200
report={}
def classify(x,y):
 if 'X' in (x,y):return 'excluded'
 if 'U' in (x,y):return 'uncertain'
 return {(-2,-2):'minus_clear',(-2,-1):'minus_mixed',(-1,-1):'minus_narrow',(0,0):'both_tie',(1,1):'plus_narrow',(1,2):'plus_mixed',(2,2):'plus_clear'}.get(tuple(sorted((x,y))),'one_tie' if 0 in (x,y) else 'split')
for name,g in score['breakdown'].items():
 counters=[collections.Counter(),collections.Counter()]
 cross=collections.Counter();joint=collections.Counter();excluded=[];ii=[]
 for i,row in byid.items():
  a,b=[oldraw[str(i)][k] for k in ('P0','P1')]
  n=b['p_fwd']+b['p_rev']-1.
  meets=a['p_fwd']+a['p_rev']-1.>.8
  tests={'full':True,'target':meets and -.1<n<.1,'switch':meets and -.1<n<.1 and min(b['p_fwd'],b['p_rev'])<.5<max(b['p_fwd'],b['p_rev']),'reversed':meets and n<=-.1,'positive_control':meets and n>.8,'old_band':meets and .1<=n<=.6}
  if not tests[name]:continue
  ii.append(i)
  pair=[tuple(assignments[i,k,ch] for ch in 'LR') for k in ('P0','P1')]
  if any('X' in t for t in pair):
   excluded.append(i);assert row['risk'];continue
  assert not row['risk']
  c,d=[classify(*p) for p in pair]
  for num,v in enumerate((c,d)):counters[num][v]+=1
  cross[c+'|'+d]+=1
  if pair[0]==(2,2) and all(v in (-1,0,1) for v in pair[1]):joint[d]+=1
 assert len(ii)==g['denominator'] and len(excluded)==g['exclusions']
 assert joint==g['clear_old_and_close_new'] and cross==g['joint']
 for k,z in zip(['P0','P1'],counters):
  assert z==g[k]['votes']
  assert z['plus_clear']+z['plus_mixed']+z['plus_narrow']==g[k]['chosen']
  assert z['minus_clear']+z['minus_mixed']+z['minus_narrow']==g[k]['alt']
 report[name]=dict(raw=len(ii),kept=len(ii)-len(excluded),withdrawn=excluded,old_clear_new_close=joint,current=counters[1])
out=dict(verified=True,method='reconstruct assignments from raw text hashes, original X6 directions and unmerged reviewer votes without private mapping',votes=len(assignments),panels=report,summary=pin(R/'results.json'),rows=pin(R/'rows.json'),script=pin(Path(__file__)))
f=R/'checks/independent.json'
if f.exists():assert get(f)==out
else:f.write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
print('independently verified',len(assignments),len(report))

