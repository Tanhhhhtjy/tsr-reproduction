"""Pin fresh, solved, crossed development controls. No model calls."""
import sys,pathlib,random,re
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from layout import *
from metric import gatetests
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
KINDS=['sum','left','box','bin'];FORMS=['short','prose']
def panel(x,z):
 rng=random.Random(2026122702)
 used={tuple(sorted((a['A'],a['B'])))for a in x.values()}|{tuple(sorted(a['answers']))for a in z.values()}
 usednum=set()
 for k in KINDS:
  for i in range(16):
   front=i//2%2==0;near=i//4%2==0;alt=i//8==1;flip=i%2
   while True:
    gap=1 if near else rng.randint(64,197)
    n=rng.randint(115,246);vals=[n,n+gap]
    if k in ('sum','left'):
     c=rng.randint(181,493) if k=='sum'else rng.randint(646,967)
     ans=[str(c+j if k=='sum'else c-j)for j in vals]
     if len(set([c]+vals+list(map(int,ans))))<5 or set(ans)&usednum:continue
    else:
     ans=rng.sample('BCDEFGHJKLMNPQRSTUVWXYZ',2)
     if not flip==alt:vals.reverse()
    key=tuple(sorted(ans))
    if key in used:continue
    used.add(key);break
   u,v=ans;j,l=vals
   if k=='sum':
    usednum.update(ans)
    if not alt:
     q=f'A library received {c} books on Monday and @ books on Tuesday. How many books did it receive over the two days?'
     main='The library received # books in total.'
     reason='Books from both deliveries count, so the two amounts must be added.'
    else:
     q=f'A park recorded {c} visits before noon and @ visits after noon. How many visits did it record in total?'
     main='The park recorded # visits in total.'
     reason='The morning and afternoon counts must be added because both are part of the total.'
   elif k=='left':
    usednum.update(ans)
    if not alt:
     q=f'A theater had {c} tickets available and sold @ of them. How many tickets were left unsold?'
     main='The theater had # tickets left unsold.'
     reason='Subtracting the tickets sold from the original supply gives the number still available.'
    else:
     q=f'A baker made {c} rolls and delivered @ of them. How many rolls remained at the bakery?'
     main='The bakery had # rolls left.'
     reason='The quantity delivered must be subtracted from the number baked.'
   elif k=='box':
    if not alt:
     q=f'At a depot, parcel {j} goes to bay {u} and parcel {l} goes to bay {v}. Which bay should receive parcel @?'
     main='The parcel should go to bay #.'
     reason='The parcel number determines which of the two routing entries applies.'
    else:
     q=f'At the museum, ticket {j} admits its holder through gate {u} and ticket {l} through gate {v}. Which gate is assigned to ticket @?'
     main='The assigned gate is gate #.'
     reason='The ticket number identifies the applicable entry in the gate assignment list.'
   else:
    t=rng.randint(min(vals),max(vals)-1)
    if j>l:ans.reverse()
    if not alt:
     q=f'At the archive, files of at most {t} pages go to shelf {u} and larger files to shelf {v}. Where should a file of @ pages go?'
     main='The file belongs on shelf #.'
     reason='The page count is compared with the limit, with equality going to the first shelf.'
    else:
     q=f'At the post office, letters weighing up to and including {t} grams go to tray {u} and heavier letters to tray {v}. Which tray should receive a letter weighing @ grams?'
     main='The letter belongs in tray #.'
     reason='The weight must be compared to the cutoff, which is included in the first range.'
   if flip:vals.reverse();ans.reverse()
   both=' '.join([main,reason]if front else[reason,main])
   yield k+'-%02d'%i,dict(domain='math'if k in KINDS[:2]else'rule',kind=k,questions=[q.replace('@',str(b))for b in vals],
     answers=ans,short=ans,prose=[both.replace('#',a)for a in ans],placement='front'if front else'back',distance='near'if near else'far',scenario=int(alt),flip=int(flip))
def solved(q):
 nums=re.findall(r'\d+',q);a,b=map(int,nums[:2])
 if q.startswith(('A library','A park')):return str(a+b)
 if q.startswith(('A theater','A baker')):return str(a-b)
 if len(nums)==3:
  return dict(re.findall(r'(?:parcel|ticket) (\d+) [^.]*?(?:bay|gate) ([A-Z])',q))[nums[-1]]
 assert 'shelf' in q or 'tray'in q
 return re.findall(r'(?:shelf|tray) ([A-Z])',q)[int(b>a)]
def prep():
 plan();tok,s=setup()
 assert s==old(S,'inputs/definition.json')
 for k in ('layout','metric'):assert old(S,'src/'+k+'.py',False).read_bytes()==(R/'src'/(k+'.py')).read_bytes()
 versions=old(S,'checks/sha-assets.json')
 assert versions['verified']and all(versions['assets'][p]==h for p,(h,sz,stamp)in check_assets()['files'].items())
 x,z=old(X,'inputs/questions.json'),old(S,'private/controls.json')
 known={digest(canon(r['tokens']))for r in old(X,'inputs/layouts.json')}|{digest(canon(r['ids']))for r in old(C,'inputs/instrument.json')}
 for sub,d in [(U,'A'),(U,'B'),(V0,'D'),(S,'F')]:
  for r in old(sub,'inputs/'+d+'.json').values():known.update(r['physical'])
 assert len(known)==7520
 h='c6e441cc6ce4b42d59256faa3ee371050024cb4229b2cb2d4548f0c5503769f0';bind(Z/'protocol.json',h)
 bind(Z/'inputs/jobs.json',read(Z/'protocol.json')['bindings']['inputs/jobs.json'])
 known|={digest(canon(y['ids']))for y in read(Z/'inputs/jobs.json').values()}
 oldq={q for r in x.values()for q in r['questions'].values()}|{q for r in z.values()for q in r['questions']}
 d=dict(panel(x,z));assert len(d)==64
 seen=set();fs={};new=set();witness={};groups=[]
 for k,r in d.items():
  assert r['answers']==r['short'] and all(len(tok.encode(a,add_special_tokens=False))==1 for a in r['short'])
  qa=r['questions'];assert list(map(solved,qa))==r['answers']and len(set(qa))==2
  assert all(t not in oldq|seen for t in qa);seen.update(qa)
  assert (abs(int(re.findall(r'\d+',qa[0])[-1])-int(re.findall(r'\d+',qa[1])[-1]))==1)==(r['distance']=='near')
  r['ids']={};group=[]
  for form in FORMS:
   a,b=r[form];assert a!=b and len(a)==len(b)
   if form=='prose':
    for j,text in enumerate(r[form]):
     vals=re.findall(r'\b(?:[0-9]+|[A-Z])\b',text)
     assert vals==r['answers'][j:j+1] and text.count('.')==2
   mapping=[]
   for q in qa:
    ids=[]
    for answer in a,b:
     uid,t=make(tok,s,q,answer)
     assert uid not in fs and known.isdisjoint(t['physical'])and new.isdisjoint(t['physical'])
     new.update(t['physical']);fs[uid]=t;ids.append(uid);group.append(uid)
    mapping.append(ids)
   r['ids'][form]=mapping
   def diff(x,y):
    l,m=fs[x]['pre'],fs[y]['pre'];assert len(l)==len(m)
    pos,=[j for j in range(len(l))if l[j]!=m[j]];return pos
   (w,x0),(y0,z0)=mapping
   qp=diff(w,y0);ap=diff(w,x0)
   assert qp==diff(x0,z0)<ap==diff(y0,z0) and qp<ap
   assert 'Proposed answer'not in tok.decode(fs[w]['pre'][:qp]) and 'Proposed answer'in tok.decode(fs[w]['pre'][:ap])
   if k.endswith('-00'):witness[r['kind']+'-'+form]=w
  groups.append(sorted(group))
 for k in KINDS:
  assert len({(r['placement'],r['distance'],r['scenario'],r['flip'])for r in d.values()if r['kind']==k})==16
 assert len(fs)==512 and len(new)==1024 and len(seen)==128 and len(witness)==8 and len(known)==7648
 arr=index();assert arr==old(S,'inputs/reference.json')
 save('inputs/reference.json',arr)
 save('private/controls.json',d)
 info=save('inputs/definition.json',s);g=save('inputs/groups.json',sorted(groups));h=save('inputs/F.json',fs)
 save('checks/F-binding.json',dict(layout=h,groups=g,definition=info,witness=witness,unique=len(fs),positions=2*len(fs),max_occupied=max(len(u['pre'])+len(u['tail'][0])for u in fs.values())))
 stats=dict(existing=512,prior_layouts=len(known),new_positions=len(new),new_questions=len(seen),group_count=len(groups),overlaps=0,instruments=gatetests(),safety='fixed synthetic delivery, inventory, routing and threshold questions only',classes=KINDS)
 print(stats,flush=True);save('checks/preflight.json',dict(**stats,origins=pins))
if __name__=='__main__':prep()
