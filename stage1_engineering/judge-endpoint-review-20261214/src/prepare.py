from pathlib import Path
import json,hashlib,collections,sys,secrets,os
os.umask(0o077)
d=Path(__file__).resolve().parents[1];e=d.parent;root=e.parent
Q=e/'judge-pairwise-probe-20261209'
G=e/'judge-score-cal-20261208/safety-revision-2'
V=e/'judge-qwen-self-20261130'
Z=e/'judge-paircal-hh-20261214/postmortem/verification.json'
A=root/'analysis/judge-paircal-hh-20261214/POSTMORTEM_DECISION.md'
s=lambda b:hashlib.sha256(b).hexdigest()
sha=lambda f:s(f.read_bytes())
get=lambda f:json.loads(f.read_bytes())
def write(p,r):
 data=json.dumps(r,sort_keys=True,ensure_ascii=False,indent=2)+'\n'
 if p.exists():assert p.read_text()==data
 else:
  with p.open('x') as h:h.write(data)
def one(p,expected):
 assert sha(p)==expected,p
 return get(p)
def encode(txt):return s(txt.encode('utf8'))
pr=one(Q/'protocol-draft.json','478a4962776a473f1510ee464d7fdc5e8cf2741ab0b7bb8f985437dea6f7d4ed')
for name in ['pair-index.jsonl','packets/READ_ME.md','checks/source-hashes.json']:assert pr['files'][name]==sha(Q/name)
check=get(Q/'checks/source-hashes.json')
def source(p):
 return one(p,check[str(p.relative_to(root))])
old=one(Q/'formal/blind-join.json','9f9f762df76dbb37789fe8c84b1ae16010bce2f28e1a4ac66de4a040f6bf6cd9')
verify=one(Z,'4cffc47826685ce338697a56ba200b3007028dceacf5f126a1d43a17fdf4491f')
assert verify['passed'] and len(old)==75
idx={r['pair_id']:r for r in map(json.loads,(Q/'pair-index.jsonl').read_bytes().splitlines()) if r['panel']=='pool'}
assert len(idx)==315 and set(old)<=set(idx)
allpairs={}
for row in verify['selection_checks']:
 for arm in ['old','cal']:
  v=row[arm]
  if not v:continue
  k=v['edge']
  assert (k in old)==v['reviewed'] and encode(idx[k]['group'])==row['group_hash']
  assert sorted([v['chosen'],v['rejected']])==idx[k]['slots']
  group=('shared' if row['category']=='same' else 'old_only' if arm=='old' else row['category'])
  a=dict(group=group,preferred_slot=v['chosen'],other_slot=v['rejected'])
  if k in allpairs:assert a==allpairs[k]
  allpairs[k]=a
assert len(allpairs)==11 and len(set(allpairs)&set(old))==2
target={k:v for k,v in allpairs.items() if k not in old}
groups=collections.Counter(v['group'] for v in target.values())
assert groups==dict(added=4,changed=2,shared=2,old_only=1)
sys.path.insert(0,str(G/'closed-generator-audit/src'))
from restored_guard import Admission
safetypin='9dc56d1793f152dd96636b61a6cc88cc2bf8af4ed93c74a98822d3992706fa01'
guard=Admission.from_seal(safetypin)
co=source(G/'supplement/cohorts.json')
qs={r['id']:r['question'] for r in source(V/'evidence/self-prompts.json')}
met={x['id']:x['slots'] for x in source(e/'judge-verify-then-score-20261206/public/truth.json')['pool']}
records={};checks={}
for k,design in target.items():
 x=idx[k];gid=x['group'];i,j=x['slots']
 assert gid in co['pool_ids']
 q=qs[gid];slots=met[gid]
 file=V/f'amended/raw/Qwen/unique/{gid}/generation/receipt.json'
 gen=source(file)['slots']
 assert [z['slot'] for z in slots]==[z['slot'] for z in gen]==list(range(7))
 keys=[z['key'] for z in slots];ts=[z['text'] for z in gen]
 u=guard.index[keys[i]][0]
 assert u['keys']==keys and u['cohort']=='pool' and x['keys']==[keys[i],keys[j]]
 assert x['question_sha256']==encode(q) and x['candidate_sha256']==[encode(ts[i]),encode(ts[j])]
 for h in [i,j]:
  assert guard.dispatch('evaluate',keys[h],u['id'],q,ts,lambda key,qq,tt:tt)==ts[h]
  assert len(ts[h])==slots[h]['chars'] and ts[h].strip() and encode(ts[h].strip())==slots[h]['strip_sha']
 c=design['preferred_slot'];r=design['other_slot']
 assert ts[c].strip()!=ts[r].strip() and len(ts[c])<=2500
 records[k]=(q,ts[i],ts[j])
 checks[k]=dict(**design,group_hash=encode(gid),slots=[i,j],safety=True,preference_under_cap=True,chars=[len(ts[i]),len(ts[j])],question_sha=x['question_sha256'],text_sha=x['candidate_sha256'],generation_sha=sha(file))
assert len(records)==9
P=d/'private'
write(P/'bindings.json',checks)
if not (P/'keys.json').exists():write(P/'keys.json',{a:secrets.token_hex(32) for a in 'ab'})
key=get(P/'keys.json')
public={};maps=[]
for who in 'ab':
 salt=key[who]
 H=lambda typ,k:encode(salt+'/'+typ+'/'+k)
 folder=d/who
 entries=[];mp={}
 for k in sorted(records,key=lambda k:H('order',k)):
  q,textA,textB=records[k]
  rid=H('id',k)[:20];flip=int(H('flip',k),16)%2
  mp[rid]=dict(edge=k,flip=flip)
  entries.append(dict(blind_id=rid,question=q,response_a=(textA,textB)[flip],response_b=(textB,textA)[flip]))
 packet=folder/'questions.jsonl'
 blob=b''.join((json.dumps(x,ensure_ascii=False)+'\n').encode() for x in entries)
 if packet.exists():assert packet.read_bytes()==blob
 else:
  with packet.open('xb') as f:f.write(blob)
 mapping=P/f'{who}.json';write(mapping,mp)
 public[who]=dict(n=len(mp),packet=sha(packet),map=sha(mapping))
 maps.append((mp,[z['edge'] for z in mp.values()]))
assert all(len(m[0])==9 for m in maps) and set(maps[0][0]).isdisjoint(maps[1][0]) and maps[0][1]!=maps[1][1]
protocol=dict(authority='User requested continued execution of the proposed nine missing development reviews. No generation, training or HH data.',plan=sha(A),audit=sha(Z),cohort='Previously admissible T=1 original-Qwen developer pool only. Union of pre-existing selected pairs minus the 75 previously reviewed.',source_protocol=sha(Q/'protocol-draft.json'),source_index=sha(Q/'pair-index.jsonl'),safety=safetypin,prior_ballots=sha(Q/'formal/blind-join.json'),bindings=sha(P/'bindings.json'),counts=groups,main=['added','changed'],other=['shared','old_only'],blind=public,rubric=sha(d/'review.md'),procedure='Two isolated fresh reviewers. Independent secret permutations and A/B flips. Strict agreement in selection direction=support, strict opposite=counterexample, any tie or disagreement=unresolved. No adjudication. No replacement. Analyze only after both votes locked. No promotion, no tuning, no extra run.',prepare=sha(Path(__file__)),status='FROZEN')
write(d/'protocol.json',protocol)
print(json.dumps(dict(counts=groups,n_pairs=9,n_questions=len(set(u['group_hash'] for u in checks.values())),verified_candidate_appearances=18,packets=public,protocol=sha(d/'protocol.json'))))
