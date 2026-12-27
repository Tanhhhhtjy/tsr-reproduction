"""Optimistic, on the archived queue only. A trace code is not answer content or verified truth."""
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from reach import *
pin(A/'CHAIN.md','4c50bd931810683ec98146acdba87948b2be6e7a8f3c586e602dd48496299cd6')
expected=json.loads((R/'checks/units.json').read_bytes())
policy={'once':'','R':'R','R+U':'RU','R+T':'RT','R+T+U':'RTU','until_C':'RTUX'}
d={z['unit']:z for z in take(V,'checks/decks.json')}
tr=take(J,'checks/trace-hashes.json')
guide={sha('veto-candidate/no-order/'+r['key']):r for r in tr}
assert len(guide)==len(tr)
c={};mi=[];spares={}
for u in expected:
 idx=u['root_sha'];a=d[idx]
 if 'MI'in groups(u):mi.append(u)
 if u['note']!='C':continue
 start=a['ids'][0];seq=''
 for j in range(1,u['depth']+1):
  identifier=a['ids'][j]
  if a['votes'][j]=='U':
   assert identifier not in guide
   code='U'
  else:
   row=guide[identifier];assert row['top'] and row['grade']==a['votes'][j] and sha(row['root'])==idx and sha('veto-candidate/no-order/'+row['first'])==start
   code=row['tag']
  seq+=code
 assert seq.endswith('C') and len(seq)==u['depth']
 c[idx]=u;spares[idx]=seq
assert len(c)==28 and len(mi)==19 and len(set(spares))==len(c)
report={}
for name,skip in policy.items():
 at=Counter();yes=[];no=[]
 for root,z in c.items():
  seq=spares[root]
  k=next(j for j,t in enumerate(seq)if t not in skip)
  at[seq[k]]+=1
  (yes if k==len(seq)-1 else no).append(z)
 table={}
 for tag,part in [('alone',[]),('MI_once',[v for v in mi if v['depth']==1]),('MI_all',mi)]:
  v=summary(part+yes)
  extra=hardcases(part+yes+no,lambda q:q not in no)
  table[tag]=dict(result=v,need_from_stopped=extra)
 report[name]=dict(first_stop=at,n=len(yes),scenarios=table)
 r0=table['MI_once']['result'];r1=table['MI_all']['result']
 print(name,len(yes),dict(at),r0['n'],r0['both']['T']['p'],r1['n'],r1['both']['T'],table['MI_all']['need_from_stopped'])
assert report['once']['scenarios']['MI_once']['result']==json.loads((R/'checks/depth.json').read_text())['coded']['MI_C'][0]
results=dict(input=origins,types=policy,by_rule=report,queue=spares,earlier=Counter(''.join(v[:-1]for v in spares.values())),code=sha(pathlib.Path(__file__).read_bytes()))
print(save('checks/chain.json',results))
