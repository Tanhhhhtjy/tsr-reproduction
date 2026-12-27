"""Independent matching, raw contemporaneous review receipts, fresh outcomes, historical pair votes, tests."""
import sys,hashlib,itertools,math
from pathlib import Path
from fractions import Fraction
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import past,record,files,sha,pins,dct,write,R
def gather():
 out=defaultdict(list);stats=Counter()
 frame=past('fresh','checks/ballots')
 keep=set(past('fresh','run/order'))-set(frame['all_risk'])
 assert len(keep)==459
 for n in range(1,8):
  label='q'+str(n);link='private/'+label+'-map'
  assigned=past('fresh',link);form=past('fresh','checks/'+label+'-pack')
  z=past('fresh','checks/'+label+'-joined')
  assert form['map_sha']==files('fresh')[1][link+'.json'] and len(form['teams'])==2
  cleaned={}
  for panel in form['teams']:
   batch=set()
   for name in panel:
    stats['sessions']+=1
    path='review/'+name+'/'
    ticket=past('fresh',path+'receipt');v=past('fresh',path+'votes')
    assert ticket['packet']==form['seats'][name]['sha256']==files('fresh')[1][path+'packet.json']
    assert ticket['votes']==files('fresh')[1][path+'votes.json'] and ticket['complete']
    assert v.keys()==assigned[name].keys() and len(v)==ticket['n']
    assert len({a[0]for a in assigned[name].values()})==len(v)
    for addr,(i,key) in assigned[name].items():
     if i not in keep:continue
     assert key not in batch;batch.add(key)
     mark=v[addr][0];assert mark in ('Y','N','U')
     out[key].append(mark);stats['marks']+=1
     assert len(out[key])<=2
   for key in batch:cleaned[key]=out[key]
  assert all(z['votes'][k]==grade and len(grade)==2 for k,grade in cleaned.items())
 return keep,out,stats
def matching(panel,rows,marks,recs):
 groups=defaultdict(list);ignored={};match=[]
 for i in sorted(rows):
  k='fresh_h' if panel=='public' else 'old_h'
  entry=marks[k,i];m=entry['k'];cl=entry['kind']if k=='fresh_h'else recs[i]['R_source']
  if m<2:ignored[i]='less_than_two';continue
  mean=sum(Fraction(t['support'])/m for t in entry['top'])
  L=sum(t['chars']for t in entry['top'])
  h=int.from_bytes(hashlib.sha256(b'TSR|topic|20261227|'+i.encode()).digest(),'big')
  groups[(cl,m)].append((L,h,mean,i))
 for tag,ll in groups.items():
  q=sorted(ll,key=lambda x:x[1])
  if len(q)%2:ignored[q.pop(0)[-1]]='odd'
  q.sort(key=lambda x:x[0])
  while q:
   low,high=sorted([q.pop(),q.pop()],key=lambda x:x[2])
   if low[2]==high[2]:
    ignored[low[-1]]=ignored[high[-1]]='equal'
   else:match.append((high[-1],low[-1]))
 return match,ignored
def test(ds,pairs,v):
 compared=0
 assert len(pairs)==v['n']
 for z,e in v['count'].items():
  results=Counter((ds[i][z],ds[j][z])for i,j in pairs)
  up=results[True,False];down=results[False,True];both=results[True,True]
  assert (up,down,both,results[False,False])==(e['up'],e['down'],e['both'],e['none']) and e['upper']==both+up and e['lower']==both+down
  odds=[1]
  for _ in range(up+down):odds=[x+y for x,y in zip([0]+odds,odds+[0])]
  prob=Fraction(sum(odds[up:]),sum(odds))
  assert str(prob)==e['tail']and e['positive']==(up>down and prob<=Fraction(1,20));compared+=1
 return compared
if __name__=='__main__':
 s=dct(R/'summary.json');res=dct(R/'checks/endpoints.json');pairs=dct(R/'checks/matched.json')
 for k,h in s['inputs'].items():record(R.parents[1]/k,h)
 assert s['outcomes']==sha(R/'checks/endpoints.json') and s['program']==sha(R/'src/combine.py')
 marks={(m['arm'],m['root']):m for m in past('peer','checks/marks')}
 public,ballots,counts=gather();order=past('fresh','run/order');visit=past('fresh','run/walk')['visited'];allslots=defaultdict(dict)
 for r in past('fresh','run/slots'):
  if r['root'] in public:allslots[r['root']][r['arm'],r['slot']]=r['sha']
 for i in public:
  vals={}
  for a in 'bh':
   cand=marks['fresh_'+a,i]['top'];obs=visit[i][a];pick=order[i][a]['first']
   assert bool(pick)==bool(cand)==bool(obs)
   if pick:assert obs[0]==cand[0]['key']==pick
   assert all(len(ballots[x])==2 for x in obs)
   before=[ballots[x]==['Y','Y']for x in obs];assert not any(before[:-1])
   vals[a]=(before[0]if pick else False,any(before))
  b,bok=vals['b'];h,hok=vals['h'];y=res['public'][i];B=marks['fresh_b',i]['top'];hb={v for (l,_),v in allslots[i].items() if l=='h'}
  assert (y['y'],y['original'],y['head'],y['T_any'],y['H_any'],y['T_only'],y['other_exist'],y['has_B'],y['overlap'])==(b,b if B else h,h,bok,hok,bok and not hok,not b and not h and (bok or hok),bool(B),bool(B and B[0]['hash']in hb))
  assert bool(y['L'])==bool(B)and (not B or y['L']==B[0]['chars'])
 meta=past('base','checks/intake');draw=past('draw','checks/units');links=past('op','private/links')
 orig=past('op','rows');allvotes=past('roles','checks/recovered');pack=past('op','protocol')
 assert past('roles','checks/independent')['verified'] and past('draw','checks/independent')['verified']
 index=past('op','private/map');tally=defaultdict(dict)
 for n,items in index.items():
  path='review/'+n+'/';ticket=past('op',path+'receipt');voice=past('op',path+'votes')
  assert ticket['votes']==files('op')[1][path+'votes.json'] and ticket['packet']==pack['seats'][n]['sha256'] and ticket['complete']
  counts['pair_sessions']+=1
  for k,(i,key,flipped)in items.items():
   if i not in draw:continue
   x=voice[k][0];sign={'L1':1,'L2':1,'R1':-1,'R2':-1,'U':0,'T':0}[x]
   assert flipped not in tally[i,key];tally[i,key][flipped]=sign*(-1 if flipped else 1)
   counts['direct_marks']+=1
 for i in draw:
  q=orig[i]['votes'];B,H,N=[q[c]=='YY' for c in 'BHR']
  bad=q['R']=='NN';w=allvotes[i]['wins'];y=res['linked'][i]
  for tag in ('BR','HR'):
   z=links[i]['labels'][tag];votes=tally[i,z['pair']]
   good=all(x*(-1 if z['reverse']else 1)>0 for x in votes.values());lost=all(x*(-1 if z['reverse']else 1)<0 for x in votes.values())
   assert len(votes)==2 and good==(tag[0]+'>R'in w) and y[tag[0]+'_win']==good and y[tag[0]+'_lost']==lost
  assert (y['B'],y['H'],y['R_good'],y['R_bad'],y['y'],y['H_usable'])==(B,H,N,bad,B and bad and 'B>R'in w,H and bad and 'H>R'in w)
  assert links[i]['L']['B']==y['L']
 for name,ids in [('public',public),('linked',set(draw))]:
  z,skip=matching(name,ids,marks,meta);p=pairs[name];d=res[name]
  assert set(z)==set(map(tuple,p['pairs']))and p['out']==skip and set(d)==ids
  counts['pairs']+=len(z)
  tests=s['samples'][name]
  valid=[(i,j) for i,j in z if not (d[i]['overlap']or d[j]['overlap']) and d[i]['L'] and d[j]['L']]
  same=[(i,j)for i,j in valid if (d[i]['L']+499)//500==(d[j]['L']+499)//500]
  for nm,ls in [('main',z),('holder',valid),('length',same)]:counts['cross_tabs']+=test(d,ls,tests[nm])
  for kind,grp in tests['subsets'].items():
   counts['cross_tabs']+=test(d,[(i,j)for i,j in z if p['metadata'][j]['kind']==kind],grp)
  for scope,subset in [('out',skip),('full',ids)]:
   for key,num in tests[scope]['count'].items():assert sum(d[j][key]for j in subset)==num
 print(counts);print(write('checks/independent.json',dict(verified=True,script=sha(Path(__file__)),data=pins,tests=counts,summary=sha(R/'summary.json'))))
