"""Use archived grades after lock. Report upper bounds only. No parameter or fitted selections."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from readsets import *
import numpy as np
data=locked();N=len(data);b=get('checks/binding.json')
assert sha(R/'checks/lock.json')=='46ea7fb75d877fd2ef122c215f0d0e0aa5dcb6eed887f934ca157a0cb7ce171f'
roles=old('roles','checks/linked.json');q=old('supply','rows.json')
assert old('roles','checks/vote-audit.json')['verified']
assert old('roles','checks/independent.json')['verified']
ref=old('stability','checks/grade-summary.json')['results']
def grade(s):return {'YY':'Y','NN':'N'}.get(s,'U')
fields=['Y','F','Fpossible','R','Rpossible','N','U']
scores=np.zeros((len(fields),N,14),dtype=bool)
valid=np.zeros((N,14),dtype=bool)
have=[];clean=[];freq=Counter()
for k,g in enumerate(data):
 i=g['i'];row=roles.get(i);have.append(row is not None);clean.append(g['uncut'])
 votes={}
 for side in 'BH':
  for z in q[i][side]:
   if z['reason']=='eligible' and z['score']==5:
    assert votes.setdefault(z['answer'],z['votes'])==z['votes']
 assert list(votes)==[a['answer']for a in g['items']]
 for j,opt in enumerate(g['items']):
  valid[k,j]=True
  h=opt['answer'];mark=grade(votes[h]);scores[fields.index(mark),k,j]=True
  if row is None:continue
  assert row['keep']
  lab=next(a for a,hash_ in row['ids'].items()if h==hash_)
  assert row['d'][lab]['single']==mark
  for m,left,right in [(1,lab,'R'),(3,'R',lab)]:
   if row['d'][left]['single']=='Y'and row['d'][right]['single']=='N':
    votes2=row['votes'].get(left+'>'+right)
    if votes2 is None:
     scores[m+1,k,j]=True;freq[fields[m]+'_unknown']+=1
    elif all(n in (1,2)for n in votes2):
     scores[m:m+2,k,j]=True;freq[fields[m]+'_measured']+=1
    else:freq[fields[m]+'_unsupported']+=1
assert np.array_equal(scores[[0,5,6]].sum(axis=0),valid.astype(int))and not (scores[2]&scores[4]).any()
allids=np.arange(N)
lookup=np.zeros((N+1,N+1),dtype=bool)
for d in range(N+1):
 for a in range(d+1):
  lookup[a,d-a]=binom95(a,d-a)
controls=list(data[0]['controls'])
bycontrol={c:np.array([g['controls'][c]for g in data])for c in controls}
def totals(x):return {k:int(v)for k,v in zip(fields,x)}
def constants(mask):
 out={}
 for c,j in bycontrol.items():
  m=scores[:,allids,j][:,mask]
  out[c]=totals(m.sum(axis=1))
  prev=ref['primary' if mask.all()else 'uncut']['full'][dict(M1_full='more_likely',M1_body='body').get(c,c)]
  assert prev['YNU']['Y']==out[c]['Y']and prev['forward']['confirmed']==out[c]['F']and prev['reverse']['confirmed']==out[c]['R']
  assert prev['forward']['ceiling']==out[c]['Fpossible']and prev['reverse']['ceiling']==out[c]['Rpossible']
 return out
def size(s):return int(s.sum())
def ceilings(access,mask):
 return totals((scores&access).any(axis=2)[:,mask].sum(axis=1))
def quantify(raw,mask,ct):
 # Deduplicate after restricting to the uncut stratum for the distinct-selector count.
 x=np.frombuffer(raw,dtype=np.uint8).reshape(-1,N)[:,mask]
 if not mask.all():
  x=np.ascontiguousarray(x)
  v=x.view(np.dtype((np.void,x.shape[1]))).reshape(-1)
  x=x[np.unique(v,return_index=True)[1]]
 col=allids[mask];seen=np.zeros_like(valid);seen[col,x]=True
 assert (seen<=valid).all()
 y=scores[0,col,x]
 t=y.sum(axis=1,dtype=np.int16)
 ok=(t>max(a['Y']for a in ct.values()));joint=ok.copy()
 nom={};p5=[]
 for c in controls:
  original=scores[0,col,bycontrol[c][mask]]
  add=y[:,~original].sum(axis=1,dtype=np.int16)
  lost=ct[c]['Y']-t+add
  ok1=lookup[add,lost]
  joint&=ok1
  nom[c]=size(ok1)
  p5.append(ok1)
 test=sum(p5[1:],p5[0].astype(np.int16))
 highest=dict(Y=int(t.max()))
 m={}
 for k,name in enumerate(fields[1:],1):
  z=scores[k,col,x].sum(axis=1,dtype=np.int16)
  highest[name]=int(z.max());m[name]=z
 front=(m['Fpossible']>ct['H']['F'])&(m['R']<=ct['H']['R'])
 favorable=(m['F']>ct['H']['F'])&(m['Rpossible']<=ct['H']['R'])
 assert not(favorable&~front).any()
 def maximum(v,m):
  return int(v[m].max())if m.any()else None
 return dict(vectors=len(x),seen_candidates=size(seen),per_question=ceilings(seen,mask),joint_max=highest,better_all_Y=size(ok),nominal_vs=nom,
             nominal_all=size(joint),most_nominal_checks=int(test.max()),optimistic_F_with_Rcap=size(front),pessimistic_F_with_Rcap=size(favorable),
             plus_Y_optimistic=size(front&ok),plus_Y_pessimistic=size(favorable&ok),nominal_all_plus_F_optimistic=size(front&joint),
             max_Fpossible_when_Y_and_Rcap=maximum(m['Fpossible'],ok&(m['R']<=ct['H']['R'])),
             max_F_when_Y_and_Rpossiblecap=maximum(m['F'],ok&(m['Rpossible']<=ct['H']['R'])),
             max_Y_when_F_and_R_optimistic=maximum(t,front),max_Y_when_F_and_R_pessimistic=maximum(t,favorable))
report={}
assert N==138 and sum(have)==137 and sum(clean)==127
for name,mask in [('primary',np.ones(N,dtype=bool)),('uncut',np.array(clean))]:
 ct=constants(mask)
 report[name]=dict(topics=size(mask),paired=size(mask&np.array(have)),control=ct,
                   candidates=int(valid[mask].sum()),inventory=ceilings(valid,mask),by={})
 print(name,report[name],flush=True)
 for unit in units+('union',):
  v={}
  for cl in classes:
   raw=take(cl,N,None if unit=='union'else unit)
   v[cl]=quantify(raw,mask,ct)
   print(name,unit,cl,*[v[cl][k]for k in ('vectors','joint_max','nominal_all','plus_Y_optimistic','plus_Y_pessimistic')],flush=True)
   del raw
  report[name]['by'][unit]=v
record('checks/bounds.json',dict(results=report,verified_inputs=used,vote_availability=freq,selection_seal=sha(R/'checks/lock.json')))

