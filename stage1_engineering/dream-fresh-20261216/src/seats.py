"""Blinded, disjoint two-stream assignment, process-integrity checks and count-only monitor."""
from pathlib import Path
import sys,hmac,collections,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
os.umask(0o077)
_key=(R/'private/blind.key').read_bytes()
def tag(*parts):
 return hmac.new(_key,'|'.join(map(str,parts)).encode(),hashlib.sha256).hexdigest()
def inventory(group,roots,bound):
 # root -> list of content keys. Root must appear at most once in each seat.
 n=sum(map(len,roots.values()));w=max([math.ceil(n/bound),*(len(v) for v in roots.values())])
 seats=[];maps={}
 for side in 'ab':
  names=[tag('seat',group,side,j)[:10] for j in range(w)]
  seats.append(names);j=0
  for root in sorted(roots,key=lambda r:tag('pos',group,side,r)):
   for key in sorted(roots[root],key=lambda s:tag('spread',group,side,root,s)):
    blind=tag('item',group,side,root,key)[:24]
    maps.setdefault(names[j%w],{})[blind]=[root,key];j+=1
  assert j==n
 assert len(maps)==2*w
 for name,seat in maps.items():
  assert len(seat)==len({r for r,k in seat.values()}) and len(seat)<=bound
  maps[name]={x:seat[x] for x in sorted(seat,key=lambda x:tag('shuffle',name,x))}
 return seats,maps
def files(group):
 return R/'private'/(group+'-map.json'),R/'checks'/(group+'-pack.json'),R/'checks'/(group+'-joined.json')
def pack(group,items,bindings,limit=65):
 # items : root -> key -> {prompt, answer}
 assert all(isinstance(i,dict) and set(i)=={'prompt','answer'} for v in items.values() for i in v.values())
 seats,maps=inventory(group,items,limit)
 meta={};total=0
 for name,desc in maps.items():
  p=R/'review'/name
  data=[dict(id=tid,**items[root][k]) for tid,(root,k) in desc.items()]
  assert len({x['prompt'] for x in data})==len(data)
  write(p/'packet.json',data);meta[name]=dict(n=len(data),sha256=hfile(p/'packet.json'))
  write(p/'binding.json',meta[name]);total+=len(data)
 f,g,_=files(group)
 write(f,maps)
 info=dict(teams=seats,seats=meta,total=total,map_sha=hfile(f),bindings=bindings,code=hfile(Path(__file__)),sealed_utc=read(g)['sealed_utc'] if g.exists() else utc(),limit=limit)
 write(g,info);print(group,'seats',len(maps),'votes',total,'sizes',dict(collections.Counter(x['n'] for x in meta.values())))
 return info
def ballots(group,items,safety=False):
 f,g,z=files(group);c=read(g);assert hfile(f)==c['map_sha']
 m=read(f);a,b=inventory(group,items,c['limit'])
 assert c['teams']==a and m==b and c['code']==hfile(Path(__file__))
 assert set(c['seats'])==set(m) and sum(len(t) for t in items.values())*2==c['total']
 result={};bad=set();proof={};count=0
 for i,team in enumerate(c['teams']):
  for name in team:
   folder=R/'review'/name
   ret=read(folder/'receipt.json');ans=read(folder/'votes.json');data=read(folder/'packet.json')
   assert read(folder/'binding.json')==c['seats'][name] and hfile(folder/'packet.json')==ret['packet']==c['seats'][name]['sha256']
   assert ret['complete'] and hfile(folder/'votes.json')==ret['votes'] and ret['n']==len(ans)==len(data)==len(m[name])==c['seats'][name]['n']
   assert set(ans)==set(m[name])=={v['id'] for v in data} and read(folder/'progress.json')==ans
   proof[name]={**ret,'receipt':hfile(folder/'receipt.json')}
   for val in data:
    key=val['id'];root,ident=m[name][key]
    assert val==dict(id=key,**items[root][ident])
    grade,why=ans[key]
    assert grade in (['X','Y'] if safety else ['X','Y','U','N']) and 3<=len(why.strip())<=220
    votes=result.setdefault(ident,[])
    assert len(votes)==i
    votes.append(grade);count+=1
    if grade=='X':bad.add(root)
 assert count==c['total'] and all(len(v)==2 for v in result.values())
 write(z,dict(seals=proof,total=count,protocol=hfile(R/'protocol.json'),inputs=c['bindings'],pack=hfile(g),risk=sorted(bad),votes=result))
 return result,bad
def brief(group,write_progress=False):
 f,g,z=files(group);info=read(g);byseat={}
 for name,data in info['seats'].items():
  p=R/'review'/name
  n=len(read(p/'progress.json')) if (p/'progress.json').exists() else 0
  done=(p/'receipt.json').exists()
  if done:
   c=read(p/'receipt.json');assert c['votes']==hfile(p/'votes.json') and c['packet']==data['sha256'] and n==c['n']==data['n']
  byseat[name]=[n,data['n'],int(done)]
 past=[read(p) for p in sorted((R/'checks').glob('*-joined.json')) if p!=z]
 status=dict(group=group,n=sum(v[0] for v in byseat.values()),total=info['total'],complete=sum(v[2] for v in byseat.values()),seats=len(byseat),remaining={k:v[:2] for k,v in byseat.items() if not v[2]},gpu_seconds=read(R/'resource-ledger.json')['seconds'],earlier_votes=sum(x['total'] for x in past))
 if write_progress:progress('PRIVATE_REVIEW',**status)
 return status
if __name__=='__main__':
 for group in sys.argv[1:]:print(json.dumps(brief(group,True)))
