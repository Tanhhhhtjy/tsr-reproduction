"""Safety and exact provenance first. Do not use reviewer selections, scores or reasons."""
from pathlib import Path
import sys,collections,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from layout_full import *
def check():
 plan();bind(P/'analysis'/I.name/'BRANCH.md','14234b7904cc95c2c31ae7363f49f1b89450067dbf4b397e103f7b245af3a151')
 assert old(L,'summary.json')['decision']==old(L,'checks/independent.json')['decision']=='REVIEW_ONLY'
 assert old(L,'checks/independent.json')['verified']
 assert old(I,'checks/verification.json')['verified']and old(W,'checks/independent.json')['verified']
 for module in ['layout','metric']:
  bind(R/'src'/(module+'.py'),sha(old(L,'src/'+module+'.py',False)))
 safe=old(D,'checks/safe.json');assert safe['passed']and safe['n']==len(safe['allow'])==199
 banned=set(safe['withheld'])|set(old(D,'checks/final-veto.json')['topics'])|set(old(G,'checks/withdrawn.json'))|set(old(O,'checks/withdrawn.json'))
 assert not (set(safe['allow'])&set(safe['withheld']))
 deny=set(old(D,'private/deny.json'))
 intake=old(D,'checks/intake.json');flags=old(D,'checks/screen.json');assert old(D,'checks/binding.json')['passed']
 proof=old(D,'checks/candidate-verification.json');assert proof['bindings'] and proof['one_per_topic']and proof['withdrawals']==6
 index=old(Q,'checks/request-index.json')
 assert len(index)==417 and sha(Q/'checks/request-index.json')=='651729dee7f50169e100a06e3c057de10932f12351ab45859b97704df895c297'
 whitelist={};topics=set()
 for i,v in intake.items():
  if v['q'] not in {r['question_sha256']for r in index.values()}:continue
  assert i in safe['allow'] and i not in banned and v['panel']=='extension'
  assert not v['near']and not v['R_markup'] and v['q']not in deny and v['q']not in topics
  topics.add(v['q'])
  assert v['hashes']['R']==v['R_locked']
  for role in 'HBR':
   tag=v['hashes'][role]
   assert tag not in deny and not flags[i][role]['historical'] and not flags[i][role]['denied']
   uid=key_for(v['q'],tag)
   assert uid not in whitelist and index[uid]==dict(question_sha256=v['q'],answer_sha256=tag)
   whitelist[uid]=(i,role)
 assert len(topics)==139 and set(whitelist)==set(index)
 # Check only the completion of pairwise-independent safety and the absence of a withdrawal code.
 pack=old(D,'checks/candidate-pack.json');mapping=old(D,'private/candidate-map.json')
 approved=collections.Counter()
 wanted=set(whitelist.values())
 for t in pack['teams']:
  seen=set()
  for k in t:
   pair='review/'+k+'/';ver=old(D,pair+'receipt.json')
   assert ver['complete'] and ver['packet']==pack['seats'][k]['sha256']
   v=old(D,pair+'votes.json')
   assert ver['votes']==sha(D/(pair+'votes.json')) and v.keys()==mapping[k].keys()
   for x,(i,role,*_)in mapping[k].items():
    if (i,role)not in wanted:continue
    assert v[x][0]!='X'and (i,role)not in seen
    seen.add((i,role))
  assert seen==wanted
  approved.update(seen)
 assert len(approved)==417 and set(approved.values())=={2}
 raw=old(D,'private/initial.json')
 safe_payload={}
 for uid,(i,k)in sorted(whitelist.items()):
  q,a=raw[i]['q'],raw[i][k];qh,ah=digest(q),digest(a)
  assert index[uid]==dict(question_sha256=qh,answer_sha256=ah)
  assert a.strip()and q.strip()and len(a)==intake[i]['length'][k]
  assert all(m not in q+a for m in ['<<<','>>>','<|','|>','\0'])
  safe_payload[uid]=(q,a)
 assert len({x[0] for x in safe_payload.values()})==139 and len(set(safe_payload.values()))==417
 return safe_payload,dict(whitelist=417,per_item_old_allowances=2,panel='extension',withdrawals_readded=0,template_collisions=0,subject_count=139,other_inputs=0,raw_reasons_printed=0)
def prepare():
 safe,rec=check()
 rec['bindings']=dict(pins)
 save('checks/safety.json',rec)
 print('safety',rec['whitelist'],rec['subject_count'])
 tok,spec=setup();assert spec==old(L,'inputs/definition.json')==old(S,'inputs/definition.json')
 old_ids=set();nrows=0
 for d,k in [(U,'A'),(U,'B'),(V0,'D'),(S,'F'),(S,'N'),(L,'F')]:
  for uid,v in old(d,'inputs/'+k+'.json').items():
   for t in v['tail']:
    # shifted RoPE and concealed request cannot be the same as one full input
    old_ids.add(digest(canon(v['pre']+t)))
    nrows+=1
 entries={};seen=set()
 for uid,(q,a)in safe.items():
  _,v=make(tok,spec,q,a)
  assert set(v['physical']).isdisjoint(old_ids) and set(v['physical']).isdisjoint(seen)
  seen.update(v['physical']);entries[uid]=v
 assert len(seen)==834
 assert read('checks/native-fingerprints.json')=={u:r['physical']for u,r in entries.items()}
 assert read('checks/capacity.json')['inputs']==sha(R/'checks/native-fingerprints.json')
 bind(R/'src/layout_full.py',sha(R/'src/layout_full.py'))
 bind(A/'CAPACITY.md',sha(A/'CAPACITY.md'))
 lens=sorted(len(v['pre'])+len(v['tail'][0])for v in entries.values())
 print('unique',len(entries),'max',max(lens),'median',lens[len(lens)//2],'total',sum(lens)*2,'old',nrows)
 report=dict(n=417,positions=834,longest=max(lens),quartiles=[lens[i]for i in [0,104,208,312,416]],separate_tokens=2*sum(lens),
   before_paired=sum(len(v['pre'])+sum(map(len,v['tail']))for v in entries.values()),against=nrows,overlap=0,
   admission=sha(R/'checks/safety.json'),definition=save('inputs/definition.json',spec),layout=save('inputs/F.json',entries),
   same_template=True,all_ids_match_native=True,bindings=pins,script=sha(Path(__file__)))
 save('checks/admission.json',report);print(report['quartiles'],report['before_paired'])
if __name__=='__main__':prepare()
