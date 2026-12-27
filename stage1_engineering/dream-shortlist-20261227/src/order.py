import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pin import *
v=source('z','checks/vectors');s=source('s','checks/choices')
assert len(v)==138 and sum(len(g['items'])for g in v)==1618
assert set(g['i']for g in v)=={k for k,c in s.items()if c['clean']}
book={};counts=Counter()
for g in v:
 k=g['i'];r=s[k];t=g['items']
 vs=r['views']
 names=[a['answer']for a in t]
 assert list(dict.fromkeys(vs['full']))==names
 a0=[names.index(r[a])for a in 'BH']
 assert a0[0]==0 and a0[1]>0 and g['uncut']==r['uncut']
 arms={a:list(dict.fromkeys(names.index(y)for y in vs[a+'_only']))for a in 'BH'}
 assert [arms[z][0]for z in 'BH']==a0
 assert set(arms['B']+arms['H'])==set(range(len(t)))
 order={}
 for m,key,field in [('body','M1_body','body_mean'),('whole','M1_full','full_mean'),('short','short','L')]:
  v0=[-a[field]if field=='L'else a[field][1] for a in t]
  seq=sorted(range(len(t)),key=v0.__getitem__,reverse=True)
  assert seq[0]==g['controls'][key]
  order[m]=seq
  counts[m+'_tied_groups']+=len(set(v0))!=len(t)
 book[k]=dict(names=names,start=a0,sides=arms,rank=order,uncut=g['uncut'])
 counts['topics']+=1;counts['unique']+=len(names);counts['uncut']+=g['uncut']
 counts['alts']+=len(names)-2;counts['two']+=min(2,len(names)-2)
assert counts['uncut']==127
assert all('votes'not in f and 'graded'not in f and 'supply'not in f and 'roles'not in f for f in files)
dig=put('checks/order.json',dict(rows=book,files=files,program=sha(Path(__file__)),binding=sha(D/'src/pin.py'),totals=counts))
print(counts,dig)
