"""Existing archive coding. No reading of any new answers, text or reasons."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
REL=('BH','HR','BR')
def two(v):
 assert len(v)==2 and set(v)<=set('YNU')
 return v[0]if v[0]==v[1]else 'U'
def which(e,v):
 assert len(v)==2 and set(v)<={None,0,1,2,-1,-2}
 return e[0]if all((x or 0)>0 for x in v)else e[1]if all((x or 0)<0 for x in v)else '?'
def links():
 p=E/'dream-roles-20261222/checks/linked.json'
 bind(p,'d3c57ab3f1f9cedf175a4d79cb7b2cf259287d1a26e3500bb704daf71ff9ef12')
 linked=read(p)
 old_in=old(D,'checks/intake.json')
 l=old(O,'private/links.json');w=old(W,'checks/dual.json');idx=old(Q,'checks/request-index.json')
 assert set(linked)==set(w)=={i for i,v in l.items()if 'R'in v['tags']}
 out={};allids=set()
 for i,d in sorted(linked.items(),key=lambda it:int(it[0])):
  grade={};single={};key={};length={}
  for c in 'BHR':
   tag=l[i]['tags'][c];qh=l[i]['q']
   assert old_in[i]['hashes'][c]==tag and old_in[i]['q']==qh
   k=key_for(qh,tag)
   assert k not in allids and idx[k]==dict(question_sha256=qh,answer_sha256=tag)
   key[c]=k;allids.add(k)
   val=d['d'][c]
   grade[c]=two(val['vote']);single[c]=val['vote'];length[c]=val['L']
   assert length[c]==old_in[i]['length'][c]
   assert (val['s']==5)==(c!='R')
  votes={e:d['votes']['>'.join(e)]for e in REL}
  wins={e:which(e,z)for e,z in votes.items()}
  strong={e:wins[e]!='?'and all(abs(x)==2 for x in z)for e,z in votes.items()}
  assert wins==w[i]['winners']and grade==w[i]['singles']
  assert d['origin']in ('M0','Mi')
  out[i]=dict(origin='M0'if d['origin']=='M0'else 'M1',grade=grade,single=single,key=key,length=length,win=wins,strong=strong)
 assert set(idx)==allids and len(out)==139
 assert collections.Counter(u['origin']for u in out.values())=={'M0':94,'M1':45}
 for e,t in zip(REL,[(47,39,53),(75,34,30),(78,26,35)]):
  assert collections.Counter(r['win'][e]for r in out.values())==dict(zip(e+'?',t))
 return out
if __name__=='__main__':
 x=links()
 print('old data only',len(x),[sum(r['grade'][a]=='Y'for r in x.values())for a in 'BHR'])
