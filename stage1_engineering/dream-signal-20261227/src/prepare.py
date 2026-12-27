"""Pin fresh, solved, crossed development controls. No model calls."""
import sys,pathlib,random,re
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from layout import *
from metric import gatetests
def panel():
 rng=random.Random(20261227)
 used_numbers=set()
 for kind in ('sum','left','box','bin'):
  for i in range(16):
   name=kind+'-%02d'%i
   if kind in ('sum','left'):
    while True:
     u=rng.randint(113,469) if kind=='sum' else rng.randint(651,976)
     x,y=sorted(rng.sample(range(111,431),2))
     A,B=(x+u,y+u) if kind=='sum' else (u-x,u-y)
     if len({u,x,y,A,B})==5 and not {A,B}&used_numbers:break
    used_numbers.update([A,B])
    p=('Compute this sum. Return just the number.\n%d + '%u if kind=='sum'
       else 'How many tokens remain? Return just the number.\nInitial count: %d\nCount removed: '%u)
   else:
    A,B=rng.sample('ABCDEFGHJKLMNPQRSTUVWXY',2)
    if kind=='box':
     x,y=rng.sample(range(101,998),2)
     if (i//2)%2:x,y=sorted([x,y])
     p='Each box has one mark. Box %d has mark %s. Box %d has mark %s. Return only the letter marking the requested box.\nRequested box: '%(x,A,y,B)
    else:
     t=rng.randint(313,716);x=rng.randint(109,t-1);y=rng.randint(t,989)
     p='File each entry under %s for scores below %d and under %s otherwise. Return only the filing letter.\nScore: '%(A,t,B)
   a,b=(str(A),str(B)) if i%2==0 else (str(B),str(A))
   worlds=[p+str(x),p+str(y)]
   if i%2:worlds.reverse()
   yield name,dict(domain='math' if kind in ('sum','left') else 'rule',kind=kind,answers=[a,b],questions=worlds)
def answer(q):
 nums=[int(v)for v in re.findall(r'\d+',q)]
 if q.startswith('Compute'):return str(sum(nums))
 if q.startswith('How many'):return str(nums[0]-nums[1])
 if q.startswith('Each box'):return dict(re.findall(r'Box (\d+) has mark (\w)',q))[str(nums[-1])]
 assert q.startswith('File')
 return re.findall(r'under ([A-Z])',q)[int(nums[1]>=nums[0])]
def index():
 d=old(V0,'private/D.json');e=old(U,'private/B.json');x=old(X,'inputs/questions.json')
 res={}
 for uid,row in sorted(d.items()):
  first=row['previous'];k=row['key'];w=row['world']
  assert e[first]==k+'|'+w and w in ('A','B')
  assert [c for c in 'AB' if x[k][c] in solve(x[k]['questions'][w])]==[w]
  for sub,dir0,key in [(V0,'D',uid),(U,'B',first)]:
   old(sub,f'raw/{dir0}/{key}.npy',False)
  res.setdefault(k,{})[w]=[first,uid]
 assert len(res)==64 and all(set(v)=={'A','B'} for v in res.values())
 return res
def prep():
 plan();tok,s=setup()
 assert old(V0,'inputs/definition.json')==s==old(U,'inputs/definition.json')
 for k in ('layout.py','metric.py'):
  assert old(V0,'src/'+k,False).read_bytes()==(R/'src'/k).read_bytes()
 old(V0,'src/run.py',False)
 known={digest(canon(r['tokens']))for r in old(X,'inputs/layouts.json')}|{digest(canon(r['ids']))for r in old(C,'inputs/instrument.json')}
 for sub,d in [(U,'A'),(U,'B'),(V0,'D')]:
  for z in old(sub,'inputs/'+d+'.json').values():known.update(z['physical'])
 assert len(known)==7008
 oldq={q for v in old(X,'inputs/questions.json').values()for q in v['questions'].values()}
 d=dict(panel());assert len(d)==64
 seen=set();fs={};ns={};positions=set();new=set()
 for k,t in d.items():
  a,b=t['answers']; assert a!=b and len(a)==len(b) and all(len(tok.encode(v,add_special_tokens=False))==1 for v in(a,b))
  t.update(full=[],null=[])
  for q,ans in zip(t['questions'],t['answers']):
   assert answer(q)==ans and q not in seen|oldq
   seen.add(q)
   temp=[];gaps=[]
   for v in a,b:
    uid,bundle=make(tok,s,q,v)
    assert uid not in fs;fs[uid]=bundle;temp.append(uid)
    assert known.isdisjoint(bundle['physical']) and new.isdisjoint(bundle['physical']);new.update(bundle['physical'])
    pre=bundle['pre'];qt=tok.encode(q,add_special_tokens=False)
    lo,=[i for i in range(len(pre))if pre[i:i+len(qt)]==qt]
    hi=lo+len(qt)
    assert tok.decode(pre[:lo]).endswith('Request\n<<<\n') and tok.decode(pre[hi:]).startswith('\n>>>\n\nProposed answer\n<<<\n'+v+'\n>>>')
    positions.add(lo)
    context=dict(pre=pre[:lo]+pre[hi:],tail=bundle['tail'],gap=[lo,hi])
    null=digest(canon(context))
    assert ns.setdefault(null,context)==context
    gaps.append(null)
   t['full'].append(temp);t['null'].append(gaps)
  assert t['null'][0]==t['null'][1] and len(set(t['null'][0]))==2
  def diff(x,y):
   l,r=fs[x]['pre'],fs[y]['pre'];assert len(l)==len(r)
   pos,=[i for i in range(len(l))if l[i]!=r[i]];return pos
  (x,y),(z,w)=t['full'];lo,hi=ns[t['null'][0][0]]['gap']
  assert lo<=diff(x,z)==diff(y,w)<hi<diff(x,y)==diff(z,w)
 assert len(fs)==256 and len(new)==512 and len(seen)==128 and len(positions)==1
 anchor=index()
 save('inputs/reference.json',anchor)
 save('private/controls.json',d)
 info=save('inputs/definition.json',s)
 for l,items in [('F',fs),('N',ns)]:
  h=save(f'inputs/{l}.json',items)
  save(f'checks/{l}-binding.json',dict(layout=h,definition=info,unique=len(items),positions=2*len(items),tokens=sum(len(u['pre'])+sum(map(len,u['tail']))for u in items.values()),max_occupied=max(len(u['pre'])+len(u['tail'][0])for u in items.values())))
 stats=dict(existing=512,labels='program only',new=len(new)+2*len(ns),null=2*len(ns),full=len(new),mask_starts=sorted(positions),distinct_new_questions=len(seen),prior_layouts=len(known),overlaps=0,instruments=gatetests(),safety='fixed ASCII boxes, filing, addition, subtraction only')
 print(stats,flush=True)
 save('checks/preflight.json',dict(**stats,origins=pins))
if __name__=='__main__':prep()
