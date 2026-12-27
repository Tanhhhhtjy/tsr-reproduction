"""Recover links independently via question/answer digests. Confirm no seat reuse."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import json
R=Path(__file__).resolve().parents[1];P=R.parent.parent
load=lambda s:json.loads((R/s).read_bytes())
dh=lambda s:sha256(s.encode()).hexdigest()
hashfile=lambda f:sha256((R/f).read_bytes()).hexdigest()
def check():
 p=load('protocol.json');assert load('freeze.json')['sha256']==hashfile('protocol.json')
 for k,v in p['pins'].items():assert hashfile(P/k)==v,k
 items=load('private/links.json');lookup={z['q']:i for i,z in items.items()}
 assert len(lookup)==140
 votes=load('private/map.json');allids=set();teams=[]
 for names in p['teams']:
  prev={}
  for z in names:
   f='review/'+z
   b=load(f+'/binding.json');d=load(f+'/packet.json')
   assert p['seats'][z]==b and b['n']==len(d) and b['sha256']==hashfile(f+'/packet.json')
   qs=set()
   for t in d:
    assert set(t)=={'id','question','left','right'} and t['id'] not in allids;allids.add(t['id'])
    i=lookup[dh(t['question'])];assert i not in qs;qs.add(i)
    ht=items[i]['tags'];x,y=dh(t['left']),dh(t['right'])
    valid=[(tag,e) for tag,e in items[i]['labels'].items() if {ht[tag[0]],ht[tag[1]]}=={x,y}]
    assert valid
    ab=set()
    for tag,e in valid:ab.add((e['pair'],int((x!=ht[tag[0]])!=e['reverse'])))
    assert len(ab)==1
    a,b=ab.pop()
    assert [i,a,b]==votes[z][t['id']]
    assert (i,a) not in prev;prev[i,a]=(x,y)
  teams.append(prev)
 assert teams[0]=={k:(v[1],v[0]) for k,v in teams[1].items()}
 assert len(teams[1])==p['pairs'] and len(allids)==p['total']==974
 print('OK',len(allids),'ordered, reversed',len(teams[0]),'distinct pairs, same-topic overlaps within each reviewer',0)
 return teams
if __name__=='__main__': check()
