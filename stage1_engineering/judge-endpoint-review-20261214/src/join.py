"""Join only a complete, independently sealed pair of reviews."""
from pathlib import Path
import sys,os,collections,json,hashlib
os.umask(0o077)
root=Path(__file__).resolve().parents[1]
E=root.parent
Q=E/'judge-pairwise-probe-20261209'
def h(data):return hashlib.sha256(data).hexdigest()
def get(p):return json.loads(p.read_bytes())
def pin(p,s):
 assert h(p.read_bytes())==s,p.name
def lines(p):return [json.loads(v) for v in p.read_bytes().splitlines()]
def save(name,obj):
 pp=root/name
 if pp.exists():assert get(pp)==obj
 else:
  with pp.open('x') as f:json.dump(obj,f,sort_keys=True,ensure_ascii=False,indent=2);f.write('\n')
protocol='af7d4f0e8c2a54efeabf1ca8df236c18756b6615a958d83732bf74f2884f07dd'
pin(root/'protocol.json',protocol)
p=get(root/'protocol.json')
pin(root/'review.md',p['rubric']);pin(root/'src/prepare.py',p['prepare'])
pin(root/'private/bindings.json',p['bindings'])
pin(Q/'formal/blind-join.json',p['prior_ballots'])
pins={}
assert len(sys.argv)==3
for side,s in zip('ab',sys.argv[1:]):
 folder=root/side
 receipt=get(folder/'receipt.json')
 assert receipt['complete'] is True and receipt['n']==9 and receipt['votes_sha256']==s
 assert receipt['packet_sha256']==p['blind'][side]['packet']
 pin(folder/'questions.jsonl',receipt['packet_sha256']);pin(folder/'votes.jsonl',s)
 pin(root/'private'/f'{side}.json',p['blind'][side]['map'])
 assert len(lines(folder/'votes.jsonl'))==9
 pins[side]=dict(receipt=h((folder/'receipt.json').read_bytes()),votes=s,packet=receipt['packet_sha256'])
save('votes-sealed.json',dict(protocol=protocol,pins=pins))
prior=set(get(Q/'formal/blind-join.json'))
db=get(root/'private/bindings.json')
assert len(prior)==75 and len(db)==9 and not prior&set(db)
aligned={};seen=set();recovered={};winners={}
for side in 'ab':
 mp=get(root/'private'/f'{side}.json')
 folder=root/side
 text={t['blind_id']:t for t in lines(folder/'questions.jsonl')}
 vv=lines(folder/'votes.jsonl')
 assert not seen&set(mp);seen.update(mp)
 assert {x['blind_id'] for x in vv}==set(mp)==set(text) and len(text)==9
 rec={}
 for x in vv:
  bid=x['blind_id'];r=mp[bid];k=r['edge'];u=db[k];t=text[bid];dec=x['choice']
  assert set(x)=={'blind_id','choice','reason'} and dec in ('A','B','TIE')
  assert isinstance(x['reason'],str) and x['reason'].strip()
  assert set(t)=={'blind_id','question','response_a','response_b'} and h(t['question'].encode())==u['question_sha']
  assert [h(t[f'response_{opt}'].encode()) for opt in 'ab']==u['text_sha'][::1-2*r['flip']]
  assert u['safety'] and u['preference_under_cap'] and u['chars'][u['slots'].index(u['preferred_slot'])]<=2500
  pos=None if dec=='TIE' else ('AB'.index(dec)^r['flip'])
  val='tie' if pos is None else 'support' if u['slots'][pos]==u['preferred_slot'] else 'reverse'
  rec[k]=dict(verdict=val,id=bid,reason=x['reason'])
 assert set(rec)==set(db)
 aligned[side]=rec
result=[]
for k,v in db.items():
 a,b=[aligned[s][k] for s in 'ab']
 av,bv=a['verdict'],b['verdict']
 status=av if av==bv and av!='tie' else 'unresolved'
 reason=status if status!='unresolved' else 'both_tie' if av==bv else 'one_tie' if 'tie' in [av,bv] else 'opposite'
 result.append(dict(pair_hash=k,question_hash=v['group_hash'],group=v['group'],consensus=status,reason_type=reason,a=a,b=b))
result.sort(key=lambda x:(x['group'],x['pair_hash']))
assert collections.Counter(t['group'] for t in result)==p['counts']
def summarize(ss):
 v=[x for x in result if x['group'] in ss]
 return dict(n=len(v),questions=len({x['question_hash'] for x in v}),**{key:sum(x['consensus']==key for x in v) for key in ['support','reverse','unresolved']},detail=dict(collections.Counter(x['reason_type'] for x in v)))
out={i:summarize([i]) for i in p['counts']}
out['primary']=summarize(p['main']);out['other']=summarize(p['other']);out['all']=summarize(p['main']+p['other'])
assert out['primary']['n']==out['primary']['questions']==6 and out['all']['questions']==8
save('decisions.json',result)
save('summary.json',dict(review_independence='same-family, fresh isolated blind sessions',protocol=protocol,counts=out,old_ballots_repeated=0,adjudications=0,details=h((root/'decisions.json').read_bytes()),session_seal=h((root/'votes-sealed.json').read_bytes()),source=h(Path(__file__).read_bytes()),gpu_hours=0,research_api=0,training=0,new_candidates=0,route='DEVELOPMENT_AUDIT_ONLY_STOP'))
print(json.dumps(out,ensure_ascii=False))
