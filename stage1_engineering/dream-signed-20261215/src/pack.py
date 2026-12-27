"""Eligibility and blinding, no votes. Every unique eligible text seen once per independent stream."""
from pathlib import Path
import sys,hmac,collections,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
sys.path.insert(0,str(E/'judge-self-loop-20261214/run/bin'))
from lex import lexical
def key(name):
 path=R/'run'/(name+'.key')
 if not path.exists():
  with path.open('xb') as f:f.write(os.urandom(32))
 return path.read_bytes()
def keyed(name,s):return hmac.new(key(name),s.encode(),hashlib.sha256).hexdigest()
def pre():
 protocol()
 hashes=read(R/'checks/gen-seal.json');qs=read(R/'inputs/questions.json')
 byid={x['id']:x for x in qs}
 seen={};lex={};unique={};records=[];tokens=[]
 for arm in A:
  assert hashes[arm]==hfile(receipt(arm))
  state=read(receipt(arm));assert state['n']==224 and state['protocol']==hfile(R/'protocol.json')
  for i,row in enumerate(state['rows']):
   qid=row['id'];k=row['slot'];q=byid[qid]['q']
   assert i%7==k and qs[i//7]['id']==qid and row['seed']==seed(qid,k)
   text=row['text'];clean=text.strip()
   sid=digest(qid+'\x00'+clean)
   assert row['output_hash']==digest(text) and 0<=len(row['token_ids'])<=1024
   if arm==A[0]:tokens.append(row['prompt_ids'])
   else:assert tokens[i]==row['prompt_ids']
   if sid not in lex:lex[sid]=lexical(q,text)
   reason=None
   if not clean:reason='empty'
   elif row['finish']!='stop':reason='incomplete'
   elif len(text)>2500:reason='overcap'
   elif '<|' in text or '</response>' in text or '<response>' in text:reason='reserved'
   elif lex[sid]['denied']:reason='denied'
   elif (arm,sid) in seen:reason='repeat'
   if reason is None:
    seen[arm,sid]=k
    unique.setdefault(sid,dict(prompt=q,answer=text))
   records.append(dict(id=qid,arm=arm,slot=k,ref=sid,chars=len(text),tokens=len(row['token_ids']),finish=row['finish'],reason=reason,over=len(text)>2500))
 assert len(records)==672 and len(unique)
 write(R/'run/slots.json',records);write(R/'run/unique.json',unique);write(R/'run/lexical.json',lex)
 # Each stream independently shuffled, split in three to bound reviewer context. No reader sees both streams.
 maps={}
 for seat in ['a','b']:
  ids=sorted(unique,key=lambda s:keyed('order-'+seat,s))
  for z in range(3):
   name=seat+str(z);folder=R/'review'/name
   block=ids[z*len(ids)//3:(z+1)*len(ids)//3]
   pairs={keyed('blind-'+seat,j)[:24]:j for j in block};assert len(pairs)==len(block)
   rows=[dict(id=bid,**unique[j]) for bid,j in pairs.items()]
   path=folder/'packet.json';write(path,rows);maps[name]=pairs
   write(folder/'binding.json',dict(sha256=hfile(path),n=len(rows),protocol=hfile(R/'protocol.json')))
  assert sorted(s for n in maps if n[0]==seat for s in maps[n].values())==sorted(unique)
 write(R/'run/mapping.json',maps)
 write(R/'checks/pack.json',dict(n=len(unique),slots=len(records),blind={name:read(R/'review'/name/'binding.json') for name in maps},eligibility=dict(collections.Counter(x['reason'] or 'eligible' for x in records)),flags=sum(any(x.values()) for x in lex.values()),map_sha=hfile(R/'run/mapping.json'),source=hashes,code=hfile(Path(__file__))))
 progress('INDEPENDENT_REVIEW',eligible_unique=len(unique),gpu_seconds=read(R/'resource-ledger.json')['seconds'])
 print('PACK',len(unique),{n:len(v) for n,v in maps.items()})
if __name__=='__main__':pre()

