from pathlib import Path
import sys,hmac,os,json,secrets,hashlib,datetime,collections
os.umask(0o077)
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
B=E/'judge-stage1-20261119/rebuild';S=B/'src/frozen/src';D=B/'run'
M=E/'past-matched-20261215'
def get(f):return json.loads(f.read_bytes())
def sha(x):return hashlib.sha256(x.encode() if type(x)==str else x).hexdigest()
def pin(f):return sha(f.read_bytes())
def put(f,x):
 body=json.dumps(x,sort_keys=True,indent=1,ensure_ascii=False)+'\n'
 if f.exists():assert f.read_text()==body,f.name
 else:f.write_text(body)
def prepare():
 f0=M/'checks/next-inventory.json'
 ref=get(f0);files={f0:pin(f0)}
 for k,h in ref['sources'].items():
  assert pin(P/k)==h;files[P/k]=h
 a=get(E/'dream-feasibility-20261215/admission.json')
 assert a['n']==100 and a['counts']['changed_tied']==74
 for k,h in a['source'].items():
  assert pin(S/k)==h;files[S/k]=h
 sys.path.insert(0,str(S))
 from score_validation import remove_invalid_candidates
 from length_pairing import select_first_distinct_pair
 for k,h in a['inputs'].items():
  assert pin(D/k)==h==get(B/'run-files-sha256.json')[k];files[D/k]=h
 idx={r['idx'] for r in a['rows'] if r['changed_if_joint'] and r['D1'] and r['D2'] and r['route']=='Mf_tie' and r['Mf_max']==r['Mi_max']==5}
 assert len(idx)==74 and idx<=set(get(P/'tsr-diag-20261109/out/ours_sample.json')['S100'])
 his={int(x['idx']) for x in get(E/'past-blind-20261215/rows.json') if x['risk']}
 assert len(his&idx)==2
 deny=set(get(M/'checks/screen.json')['prior_risk_hashes'])
 for item in get(M/'standalone/checks/restricted-hashes.json').values():deny.update([item['original'],item['question'],*item['candidate_hashes']])
 tv=get(M/'private/texts.json')
 for k in get(M/'results.json')['risk']:deny.update(map(sha,tv[str(k)].values()))
 deny.update(get(E/'dream-signed-20261215/checks/restricted.json')['case_ids'])
 for path in [M/'checks/screen.json',M/'standalone/checks/restricted-hashes.json',M/'results.json',M/'private/texts.json',E/'dream-signed-20261215/checks/restricted.json']:files[path]=pin(path)
 def selected(name):
  records=get(D/f'data/iter1/1_{name}_judgement.json')
  return {i:remove_invalid_candidates(records[i]) for i in idx}
 h,r,l=map(selected,['chosen','rejected','future'])
 def triples(subset):
  return collections.Counter((t['prompt'],t['chosen'][-1]['content'],t['rejected'][-1]['content']) for t in map(json.loads,(D/subset/'train.json').read_text().splitlines()))
 c1=triples('data/iter1/D1');c2=triples('data/iter1_future_tie_charcap_distinct/D2')
 legacy=get(M/'checks/ours.json')
 sys.path.insert(0,str(E/'judge-self-loop-20261214/run/bin'))
 from lex import lexical
 files[E/'judge-self-loop-20261214/run/bin/lex.py']=pin(E/'judge-self-loop-20261214/run/bin/lex.py')
 files[M/'checks/ours.json']=pin(M/'checks/ours.json')
 lines={};checks={};texts={};blocked={}
 for i in sorted(idx):
  p=h[i]['prompt'];assert p==l[i]['prompt']==r[i]['prompt'] and sha(p)==legacy[str(i)]['q']
  one=select_first_distinct_pair(h[i],r[i],max_chosen_characters=2500)
  two=select_first_distinct_pair(h[i],r[i],l[i],max_chosen_characters=2500)
  assert one['valid'] and two['valid'] and one['chosen']['source']=='Mi' and two['chosen']['source']=='Mf'
  assert one['chosen_score']==two['chosen_score']==5 and one['rejected']==two['rejected']
  u,v,neg=one['chosen']['text'],two['chosen']['text'],one['rejected']['text']
  assert u!=v and u.strip()!=neg.strip()!=v.strip() and 0<len(u)<=2500 and 0<len(v)<=2500
  assert c1[p,u,neg]>=1 and c2[p,v,neg]>=1
  j=str(i)
  lines[j]=dict(q=sha(p),D1=sha(u),D2=sha(v),L1=len(u),L2=len(v),negative=sha(neg),same_stripped=u.strip()==v.strip(),low=one['rejected_score'])
  if i in his:blocked[j]='previous_index';continue
  if {sha(p),sha(u),sha(v)} & deny:blocked[j]='past_hash';continue
  checks[j]=[lexical(p,u),lexical(p,v)]
  if any(x['denied'] for x in checks[j]):blocked[j]='denylist';continue
  texts[j]={'D1':u,'D2':v,'prompt':p}
 assert len({t['q'] for t in lines.values()})==len(lines)
 put(R/'checks/rows.json',lines)
 put(R/'checks/safety.json',dict(blocked=blocked,flags=checks,prior_n=len(deny),flagged_n=sum(any(z['topic'] or z['refusal'] or z['historical'] for z in x) for x in checks.values()),admitted=len(texts)))
 print('rows',len(lines),'prior',len(deny),'withheld',blocked,'admit',len(texts),'same after strip',sum(t['same_stripped'] for t in lines.values()))
 assert len(texts)+len(blocked)==74 and len(texts)<=72 and len(texts)>0
 assert not any(lines[i]['same_stripped'] for i in texts)
 key=R/'private/key'
 if not key.exists():
  with key.open('xb') as f:f.write(secrets.token_bytes(32))
 k=key.read_bytes()
 def mix(s):return hmac.new(k,s.encode(),hashlib.sha256).hexdigest()
 panels=[['oak','ash','pine'],['elm','larch','willow']]
 seats={seat:{} for series in panels for seat in series}
 for z,panel in enumerate(panels):
  seq=sorted(texts,key=lambda i:mix(str(z)+'idx'+i))
  for n,i in enumerate(seq):
   for offset,stage in enumerate(['D1','D2']):
    name=panel[(n+offset)%3]
    blind=mix(name+'|'+i+'|'+stage)[:24]
    seats[name][blind]=[i,stage]
 pack={}
 for name,ids in seats.items():
  folder=R/'review'/name;folder.mkdir(exist_ok=True)
  data=[dict(id=t,prompt=texts[i]['prompt'],answer=texts[i][stage]) for t,(i,stage) in sorted(ids.items(),key=lambda e:mix('sort'+e[0]))]
  assert len({v['prompt'] for v in data})==len(data)
  assert abs(sum(1 if v[1]=='D1' else -1 for v in ids.values()))<=1
  put(folder/'packet.json',data)
  pack[name]=dict(n=len(data),sha256=pin(folder/'packet.json'));put(folder/'binding.json',pack[name])
 assert sum(v['n'] for v in pack.values())==len(texts)*4
 put(R/'private/map.json',seats)
 for f in [A/'DECISION.md',R/'src/prepare.py',R/'src/reader.py',R/'review/HOW.md',R/'review/RUBRIC.md',R/'private/map.json',R/'checks/rows.json',R/'checks/safety.json']:files[f]=pin(f)
 assert pin(R/'review/RUBRIC.md')==pin(M/'standalone/review/RUBRIC.md')
 spec=dict(state='FROZEN',source='tsr-stage1-a800-rebuild-20261119T095410Z; previously released S100 only',subset='joint D1 and D2 kept, same negative, changed due to Mf preference in 5:5 tie',original_n=74,precluded=blocked,n=len(texts),panels=panels,bindings={str(f.relative_to(P)):d for f,d in files.items()},packets=pack,approval='same-family exploratory; veto X removes entire topic',primary='NN=>YY vs YY=>NN; two clear ratings required for both sides. Any U or split separate; descriptive sensitivities and bounds per DECISION.md')
 put(R/'protocol.json',spec)
 if not (R/'freeze.json').exists():put(R/'freeze.json',dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256=pin(R/'protocol.json')))
 print(get(R/'freeze.json'),{k:v['n'] for k,v in pack.items()})
if __name__=='__main__':prepare()
