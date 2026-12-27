"""Read reviewer packets by content, without the seat allocation, links or the primary statistics."""
import sys,json,hashlib,math,itertools,collections
from pathlib import Path
D=Path(__file__).resolve().parents[1]; E=D.parent
j=E/'dream-disagreement-20261216';g=E/'dream-supply-20261216'
def get(f):return json.loads((D/f).read_bytes())
def h(y):return hashlib.sha256(y.encode() if type(y)==str else y).hexdigest()
def pin(f):return h((D/f).read_bytes())
def data():
 cfg=get('protocol.json');assert pin('protocol.json')==get('freeze.json')['sha256']=='734936a279914d0a2ff82e0ce9239c991a2ccf0086d4809f3944471aab0c0b2d'
 out=[];signed=dict(x.split() for x in (D/'logs/returns.txt').read_text().splitlines())
 for panel in cfg['teams']:
  votes={}
  for person in panel:
   p=D/'review'/person; seen=set()
   records=get(p/'packet.json');slip=get(p/'receipt.json');decisions=get(p/'votes.json')
   assert signed[person]==slip['votes']==pin(p/'votes.json')==pin(p/'progress.json')
   assert cfg['seats'][person]['sha256']==pin(p/'packet.json')==slip['packet']
   assert set(decisions)=={r['id']for r in records} and len(decisions)==len(records)==slip['n']
   for t in records:
    k=tuple(map(h,[t['question'],t['left'],t['right']]))
    assert k not in votes and k[0] not in seen;seen.add(k[0])
    votes[k]=decisions[t['id']][0]
  out.append(votes)
 assert len(out[0])==487 and set(out[0])=={(a,c,b) for a,b,c in out[1]}
 return out
def cp(k,n):
 # Bisection of exact binomial tails, independent of beta quantiles
 def find(k):
  if k==0:return 0
  def prob(p):return sum(math.comb(n,j)*p**j*(1-p)**(n-j) for j in range(k,n+1))
  a,b=0.,1.
  for _ in range(70):
   m=(a+b)/2
   if prob(m)>=.025:b=m
   else:a=m
  return a
 return find(k),1-find(n-k)
def contrast(tab,choices):
 k=sum(t and not s for t,s in choices);l=sum(s and not t for t,s in choices)
 n=len(choices);eq=n-k-l
 assert [tab[y] for y in ['target','reference','n','gain','loss']]==[sum(t for t,s in choices),sum(s for t,s in choices),n,k,l]
 counts=collections.Counter()
 # conditional on number of discordant draws, enumerate how many win
 for i in range(n+1):
  for a in range(i+1):counts[2*a-i]+=math.comb(n,i)*eq**(n-i)*math.comb(i,a)*k**a*l**(i-a)
 assert sum(counts.values())==n**n
 v=sorted(counts);hist=list(itertools.accumulate(counts[u] for u in v))
 ends=[100*next(u for u,t in zip(v,hist) if 40*t>=z*n**n)/n for z in (1,39)]
 assert ends==tab['ci']
 p=sum(math.comb(k+l,b) for b in range(k+l+1) if abs(k+l-2*b)>=abs(k-l))/2**(k+l)
 assert p==tab['two_sided']
def main():
 v=data();s=get('summary.json');record=get('rows.json')
 z=get(g/'rows.json');prev=get(j/'rows.json');pre=get(j/'private/initial.json');denied=set();seen=set()
 conversion={'X':'X','L2':2,'R2':-2,'L1':1,'R1':-1,'U':None,'T':0}
 stats=collections.defaultdict(collections.Counter);matched=collections.defaultdict(list);swing=collections.defaultdict(list)
 for i,t in z.items():
  truth=pre[i];p={c:h(truth[c]) for c in 'BHR' if c in truth}
  y=prev[i]['votes'];q=h(truth['q'])
  cand=[(abs(e['L']-len(truth['B'])),idx,e['answer']) for idx,e in enumerate(t['B']+t['H']) if e.get('votes')=='YY' and e['score']==5]
  if y['B']!='YY' and cand:p['A']=min(cand)[2]
  out={}
  for tag in ('BH','BR','HR','AB','AR'):
   if not all(c in p for c in tag):continue
   key=(q,p[tag[0]],p[tag[1]]);rev=(q,key[2],key[1])
   seen.add(key if key in v[0] else rev)
   pair=[]
   for votes in v:
    assert (key in votes)+(rev in votes)==1
    value=conversion[votes.get(key,votes.get(rev))]
    if value=='X':denied.add(i)
    elif value is not None and rev in votes:value=-value
    pair.append(value)
   out[tag]=pair
  if i in denied:continue
  assert out==record[i]['directions']
  counts={}
  for tag,(a,b) in out.items():
   outcome=('unknown' if None in (a,b) else 'win' if a>0 and b>0 else 'loss' if a<0 and b<0 else 'tie' if a==b==0 else 'one_tie' if not (a*b) else 'conflict')
   stats[tag].update([outcome,'n'])
   if a==b and a:stats[tag].update([{1:'slight',-1:'slight_loss',2:'clear',-2:'clear_loss'}[a]])
   elif outcome=='win':stats[tag].update(['mixed_win'])
   counts[tag]=dict(win=outcome=='win',loss=outcome=='loss',slight=a==b==1,clear=a==b==2)
  if 'AR' in out:
   for k in ['win','loss','slight','clear']:swing[k].append([counts[arm+'R'][k] for arm in 'AB'])
   vals=[counts[o]['win'] for o in ('AB','AR','BR')]
   stats['double'].update(dict(n=1,better_both=all(vals[:2]),strict_new=all(vals[:2]) and not vals[2],strict_lost=vals[2] and not vals[1]))
  if 'BR' in out:
   vals=[]
   for a in 'HB':
    good=y[a]=='YY';vk=counts[a+'R']
    vals.append(dict(standalone=good,over_R=vk['win'],slight=vk['slight'],clear=vk['clear'],joint=good and vk['win'],joint_slight=good and vk['slight'],joint_clear=good and vk['clear'],joint_R_NN=good and vk['win'] and y['R']=='NN'))
   for k in vals[0]:matched[k].append([row[k] for row in vals])
 assert set(record)==set(z)-denied and sorted(denied)==get('checks/withdrawn.json') and seen==set(v[0])
 for key,tab in stats.items():
  if key=='double':assert all(s['tables']['double_all'][n]==a for n,a in tab.items())
  else:assert tab==collections.Counter(s['tables'][key])
 for k,vv in matched.items():contrast(s['matched_H_minus_B'][k],vv)
 for k,vv in swing.items():contrast(s['matched_A_minus_B_on_gap'][k],vv)
 k=stats['AB']['win']
 for code,n in [('corroboration',stats['AB']['n']),('original_denominator',41)]:
  line=s[code];v1,v2=cp(k,n)
  assert abs(v1-line['ci'][0])<1e-12 and abs(v2-line['ci'][1])<1e-12
  assert line['p']==1-sum(math.comb(n,j)for j in range(k))/2**n
  assert line['majority']==(v1>.5)
 assert (s['route']=='CONDITIONAL_MAJORITY_ONLY')==s['corroboration']['majority']
 f=D/'checks/independent.json';item=dict(verified=True,summary=pin('summary.json'),raw_votes=2*len(seen),content_joins=len(seen),paired_intervals=len(matched)+len(swing),primary_ends=2,matched_all_orientations=True,program=pin(__file__))
 if f.exists():assert get(f)==item
 else:f.write_text(json.dumps(item,sort_keys=True,indent=1)+'\n')
 print(item)
if __name__=='__main__':main()
