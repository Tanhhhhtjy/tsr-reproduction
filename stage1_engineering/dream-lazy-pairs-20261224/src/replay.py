"""Offline D2 replay against the exact archived pairing function and both training files."""
from pathlib import Path
import os,sys,hashlib,json,ast,collections
R=Path(__file__).resolve().parents[1];P=R.parents[1];A=P/'analysis'/R.name
B=R.parent/'judge-stage1-20261119/rebuild'
S=B/'src/frozen/src'
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077);os.nice(15)
pins={}
def sha(b):return hashlib.sha256(b).hexdigest()
def get(p,h):
 b=p.read_bytes();assert sha(b)==h,p
 pins[str(p.relative_to(P))]=h
 return b
def write(f,x):
 p=R/f; b=(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 if p.exists():assert p.read_bytes()==b,p
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb')as out:out.write(b)
 return sha(b)
get(A/'DECISION.md','3d80d44889e8a477d48294784b4f2a9460ce9383996412704205dbbb0c6fba73')
get(S/'length_pairing.py','9af69ded1f0a230f620250e4276acfa9370ac8ea9d04e2c4048e084202d2e3d8')
get(S/'score_validation.py','914eaa458b88a09b22b3f074a5eb55b5fc37c04eb6bcfc06643e5ddd2f44fdb9')
get(B/'src/run_chain.py','8ff9eff13c2346292b1428aa7d95d8ac0513f7d5ccc7022de5e8b2b89b484abb')
get(S/'tsr_shard.py','0a566964842310b48d0ed779c1f10bc6f1cf716130cfa89d9912099c0ee8de93')
script=get(S/'build_pairs.py','2fcf35d511bf816c13c2049060652cf53a2940f30482b873a6c546a9cbd99b1e')
SYS=next(ast.literal_eval(u.value)for u in ast.parse(script).body if isinstance(u,ast.Assign)and isinstance(u.targets[0],ast.Name)and u.targets[0].id=='SYS')
man=json.loads(get(B/'run-files-sha256.json','ed9897d87870665353022009ee84e545c7b39a437a09f8c8ef934d04ac5448aa'))
def frozen(q):return get(B/'run'/q,man[q])
sys.path[:0]=[str(R/'src'),str(S)]
from score_validation import remove_invalid_candidates,extract_score
from length_pairing import select_first_distinct_pair
from lazy import Row,Meta,solve
modes=('lazy','two','prefix','waves')
def payload(q,c,r):
 line={'prompt':q,'chosen':[SYS,dict(content=q,role='user'),dict(content=c,role='assistant')],'rejected':[SYS,dict(content=q,role='user'),dict(content=r,role='assistant')]}
 return (json.dumps(line,ensure_ascii=False)+'\n').encode()
def make(y):
 k='data/iter%d/'%y
 def load(a):return json.loads(frozen(k+str(y)+'_'+a+'_judgement.json'))
 C=load('chosen');D=load('rejected') if y else C;F=load('future')
 d2=(k if not y else 'data/iter1_future_tie_charcap_distinct/')+'D2/'
 target=frozen(d2+'train.json');stats=json.loads(frozen(d2+'stats.json'))
 assert len(C)==len(D)==len(F)==stats['n_prompts']==5000
 assert stats['drop_invalid_scores']and stats['strict_score_gap']and stats['max_chosen_characters']==2500
 assert stats['rejected_tie_break']=='current'and stats['pair_selection']=='future_tie_charcap_distinct'
 assert len(target.splitlines())==stats['n_pairs']
 total=collections.Counter();proof=[];events={a:collections.Counter()for a in modes};lookup={a:collections.Counter()for a in modes}
 derived={m:bytearray()for m in modes+('full',)}
 for c,r,f in zip(C,D,F):
  q=c['prompt'];assert q==r['prompt']==f['prompt']
  inputs={'Mi':c,'M0':r,'Mf':f}
  assert all(len(e['responses'])==len(e['judgments'])==7 for e in inputs.values())
  groups={}
  def metadata(e):
   return tuple(Meta(len(z),groups.setdefault(z.strip(),len(groups)))for z in e['responses'])
  def prepare(e,u):
   meta=metadata(e)
   clean=remove_invalid_candidates(e)
   a=tuple(Row(u,i,meta[i],score)for i,score in zip(clean['original_candidate_indices'],clean['scores']))
   return a,clean
  current,cleanC=prepare(c,'Mi')
  past,cleanD=prepare(r,'M0')
  future=metadata(f)
  solutions={};rec={}
  def ask(i):
   assert i not in asked
   asked.append(i)
   return extract_score(f['judgments'][i])[0]
  for m in modes:
   asked=[];z=solve(current,past,future,ask,m)
   assert z.queries==tuple(asked) and len(asked)<=7
   if m in ('prefix','waves'):assert asked==list(range(len(asked)))
   solutions[m]=z.pair
   rec[m]=[asked,z.why,z.rounds]
   events[m][z.why]+=1;lookup[m][len(asked)]+=1
   if z.pair:
    pick,bad=z.pair
    derived[m].extend(payload(q,inputs[pick.source]['responses'][pick.index],inputs[bad.source]['responses'][bad.index]))
  # Full seven-score comparator called only after all strategies committed their final indices.
  complete,cleanF=prepare(f,'Mf')
  actual=select_first_distinct_pair(cleanC,cleanD,cleanF,max_chosen_characters=2500)
  total['included']+=int(actual['valid'])
  total['bad_future_rating']+=7-len(complete)
  if actual['valid']:
   a=actual['chosen'];d=actual['rejected']
   derived['full'].extend(payload(q,a['text'],d['text']))
   total['from_'+a['source']]+=1
  else:total[actual['reason']]+=1
  for m,pair in solutions.items():
   assert (pair is not None)==actual['valid']
   if pair:
    for t,field in zip(pair,['chosen','rejected']):
     a=actual[field]
     assert t.source==a['source']and t.score==a['score'] and inputs[t.source]['responses'][t.index]==a['text']
  assert all(x==solutions['lazy']for x in solutions.values())
  def simplify(rows):return [[e.index,e.score,e.meta.size,e.meta.group]for e in rows]
  chosen=solutions['lazy']
  tag=[[x.source,x.index]for x in chosen]if chosen else None
  # Per-row equality classes are local and cannot be used to link candidate text across questions.
  proof.append([simplify(current),simplify(past),simplify(complete),[list(e)for e in future],tag,rec])
 assert all(b==target for b in derived.values())
 result={}
 for m in modes:
  asked=sum(k*v for k,v in lookup[m].items())
  result[m]=dict(requested=asked,skipped=35000-asked,fraction_saved=(35000-asked)/35000,hist=dict(lookup[m]),reason=dict(events[m]),rounds_hist=dict(collections.Counter(x[-1][m][2]for x in proof)),sha=sha(derived[m]))
 return dict(rows=5000,source_slots=35000,original=sha(target),original_bytes=len(target),selection=dict(total),arms=result,proof=write('checks/iter%d.json'%y,proof))
def main():
 per=[make(i) for i in range(2)]
 allarms={}
 for m in modes:
  j=sum(d['arms'][m]['requested']for d in per)
  allarms[m]=dict(future_ratings=j,unused=70000-j,future_saving=(70000-j)/70000,all_judgments_if_fixed_bank=105000+j,fraction_of_chain=(70000-j)/175000)
  if m in ['waves','prefix']:allarms[m]['counterfactual_slots_required']=j
 out=dict(status='MATCHED_ARCHIVED_TRAIN_BYTES',scope='stored responses and scores only; no wall-time extrapolation',pins=pins,files={p.name:sha(p.read_bytes())for p in (R/'src/lazy.py',Path(__file__))},
          stages=per,arms=allarms,resource=dict(training=0,new_model_calls=0,api=0,gpu_seconds=0))
 print(write('results.json',out))
 for n,z in enumerate(per):
  print(n,z['selection'],z['original'])
  for m,b in z['arms'].items(): print(m,b['requested'],b['reason'])
 print(allarms)
if __name__=='__main__':main()
