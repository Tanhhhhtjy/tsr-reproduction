"""Check the past vote receipts without opening any packets or printing any responses."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
memo_single=defaultdict(dict);memo_pair=defaultdict(dict);ready=[]
supply=old('supply','rows.json');meta=old('disagreement','checks/intake.json')
pairs=old('opportunity','private/links.json');w=get('checks/linked.json')
chosen={i for i,v in pairs.items()if 'R'in v['tags']}
assert chosen==set(w)
assert not chosen&set(old('supply','checks/withdrawn.json'))
for project,group in [('disagreement','candidate'),('supply','supply'),('opportunity','')]:
 cfg=old(project,'checks/'+group+'-pack.json' if group else 'protocol.json')
 who=old(project,'private/'+(group+'-'if group else '')+'map.json')
 names=sum(cfg['teams'],[])
 assert len(cfg['teams'])==2 and len(set(names))==len(names)==len(who)
 keep=0
 for phase,team in enumerate(cfg['teams']):
  for juror in team:
   d='review/'+juror+'/'
   sel=who[juror];hdr=old(project,d+'receipt.json')
   vote=old(project,d+'votes.json')
   assert set(sel)==set(vote) and hdr['packet']==cfg['seats'][juror]['sha256'] and hdr['votes']==memo[next(k for k in deps if k.startswith(project+'-'))][d+'votes.json']
   involved=set()
   for cid,line in sel.items():
    i,key=line[:2]
    if i not in chosen:continue
    assert i not in involved;involved.add(i)
    value=vote[cid][0];assert value!='X'
    if group:
     if group=='candidate':
      assert key in meta[i]['hashes']
      key=meta[i]['hashes'][key]
     if key not in w[i]['ids'].values():continue
     assert phase not in memo_single[i,key];memo_single[i,key][phase]=value
    else:
     sign={'T':0,'L1':1,'L2':2,'R1':-1,'R2':-2,'U':None}[value]
     if line[2] and sign is not None:sign=-sign
     assert phase not in memo_pair[i,key]
     memo_pair[i,key][phase]=[line[2],sign]
    keep+=1
 ready.append(dict(source=project,panels=len(names),used=keep))
derived={}
assert len(memo_single)==1870 and len(memo_pair)==485
for i,row in w.items():
 stamp=row['ids'];back={x:v for v,x in stamp.items()}
 assert len(back)==len(stamp)
 for k,j in stamp.items():
  u=memo_single[i,j];s=''.join(u[p]for p in (0,1))
  assert s==row['d'][k]['vote'] and grade(s)==row['d'][k]['single']
  if k=='R':continue
  tag=''.join(k1 for k1 in 'BH'if any(a['answer']==j and a['reason']=='eligible'for a in supply[i][k1]))
  assert tag==row['d'][k]['where']
 votes={}
 t=pairs[i]
 for pair,u in t['labels'].items():
  addr=memo_pair[i,u['pair']]
  assert len(addr)==2 and addr[1][0]+addr[0][0]==1
  left,right=[back[t['tags'][name]]for name in pair]
  for k,c in [(left+'>'+right,1),(right+'>'+left,-1)]:
   seq=[addr[side][1] for side in (0,1)]
   vals=[a*c*(-1 if u['reverse'] else 1)if a is not None else None for a in seq]
   assert k not in votes or votes[k]==vals
   votes[k]=vals
 assert votes==row['votes']
 derived[i]=dict(Y=sorted(k for k,val in stamp.items()if set(memo_single[i,val].values())=={'Y'}),
      N=sorted(k for k,val in stamp.items()if set(memo_single[i,val].values())=={'N'}),
      measured=sorted(votes),wins=sorted(k for k,u in votes.items()if all(x in [1,2]for x in u)))
assert sum(x['used']for x in ready)==2*(len(memo_single)+len(memo_pair))
chk=dict(verified=True,inputs=records,individual_texts=len(memo_single),unique_pairs=len(memo_pair),sources=ready,
    vote_entries=sum(x['used']for x in ready),derived_hash=save('checks/recovered.json',derived))
save('checks/vote-audit.json',chk)
print('signed historical codes used by frame',ready,chk['vote_entries'])
