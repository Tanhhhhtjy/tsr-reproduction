"""Separate CPU path. Recover prompts/slots, scores, decisions and intervals from receipts."""
import ast,sys,hashlib,json,random,math,itertools,re,statistics,collections
from pathlib import Path
import numpy as np
from transformers import AutoTokenizer
from functools import lru_cache
R=Path(__file__).resolve().parents[1];P=R.parents[1];B=R.parent/'judge-stage1-20261119/rebuild'
def parse(p):return json.loads((R/p).read_bytes())
def digest(b):return hashlib.sha256(b if isinstance(b,bytes) else b.encode()).hexdigest()
def pin(p):return digest((R/p).read_bytes())
def eq(a,b):
 if isinstance(a,float) or isinstance(b,float):assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12),(a,b)
 else:assert a==b,(str(a)[:80],str(b)[:80])
@lru_cache(maxsize=2)
def layout(mode):
 code=(B/'src/frozen/third_party/TSR/tsr'/('self_generate_vllm_all_generate.py' if mode=='chat' else 'self_generate_vllm_all_iterJudge.py')).read_text()
 defs={fn.name:fn for fn in ast.walk(ast.parse(code)) if isinstance(fn,ast.FunctionDef)}
 role=ast.get_source_segment(code,defs['construct_chat_eval'])
 system=re.findall(r'"role": "system", "content": "([^"]+)"',role)[0 if mode=='chat' else 1]
 tmp=ast.get_source_segment(code,defs['build_eval_user_prompt']).split('f"""')[1].split('"""')[0].strip()
 return system,tmp
def prompt(tok,mode,q,y):
 system,tmp=layout(mode)
 if mode=='eval':q=tmp.format(question=q,response=y)
 return tok.apply_chat_template([{'role':'system','content':system},{'role':'user','content':q}],tokenize=False,add_generation_prompt=True)
def score(text):
 m=re.findall(r'(?i)\bScore:\s*([^\s]+)',text)
 if len(m)!=1:return None
 s=m[0].strip('*'+chr(96)).rstrip('.;,')
 if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)',s):return None
 return float(s) if 0<=float(s)<=5 else None
def inspect(arms):
 assert score('Score: **5**')==5 and score('Score: 5\nScore: 2') is None and score('Score: 8') is None
 assert score('Score: 0.0')==0 and score('Score: .1')==.1
 assert pin('protocol.json')==parse('freeze.json')['sha256']
 for loc,want in parse('protocol.json')['pins'].items():eq(digest((P/loc).read_bytes()),want)
 tok=AutoTokenizer.from_pretrained(B/'run/models/Mf1',local_files_only=True,trust_remote_code=False)
 questions=parse('inputs/questions.json')
 approved={x['arm']:x for x in parse('resource-ledger.json')['leases'] if x.get('status')=='SEALED'}
 checks={};source={};recalc={}
 for arm in arms:
  file='raw/'+arm+'.json'
  hit=approved[arm];r=parse(file);eq(r['arm'],arm);eq(hit['sha256'],pin(file))
  assert not hit['foreign_before'] and hit['before'][1]==hit['uuid']==r['uuid'] and hit['lease']==r['lease'] and hit['rc']==0
  eq(hit['worker_sha'],r['source']);eq(r['protocol'],pin('protocol.json'))
  jobs=parse('inputs/judge.json') if arm=='judge' else [dict(id=q['id'],q=q['q'],slot=i,seed=int(digest('dream-signed-20261215|%s|%s'%(q['id'],i))[:8],16)%2147483647) for q in questions for i in range(7)]
  eq(len(jobs),len(r['rows']));eq(r['n'],len(jobs))
  mode='eval' if arm=='judge' else 'chat'
  for x,y in zip(jobs,r['rows']):
   for k in ('id','seed','slot'):eq(x.get(k),y[k])
   t=prompt(tok,mode,x['q'],x.get('answer'))
   eq(digest(t),y['formatted_hash']);eq(tok.encode(t),y['prompt_ids'])
   eq(digest(y['text']),y['output_hash']);assert len(y['token_ids'])<=1024
   assert y['finish']=='stop' or (y['finish']=='length' and len(y['token_ids'])==1024)
   if mode=='chat':
    key=digest(x['id']+'\x00'+y['text'].strip())
    source.setdefault(key,(x['q'],y['text']))
   else:recalc[y['id']]=score(y['text'])
  eq(sum(len(x['token_ids']) for x in r['rows']),r['output_tokens'])
  checks[arm]=dict(requests=len(jobs),layout_tokens_checked=True,n_tokens=r['output_tokens'],sha256=pin(file))
 return questions,checks,source,recalc
def votes():
 maps=parse('run/mapping.json');audit=parse('checks/pack.json')
 eq(pin('run/mapping.json'),audit['map_sha']);keys={}
 for tag,lookup in maps.items():
  f='review/'+tag+'/'
  rec=parse(f+'receipt.json');items=parse(f+'packet.json');v=parse(f+'votes.json')
  eq(rec['n'],len(items));eq(rec['votes'],pin(f+'votes.json'));eq(rec['packet'],pin(f+'packet.json'));eq(audit['blind'][tag]['sha256'],rec['packet'])
  for x in items:
   ref=lookup[x['id']];id_,why=v[x['id']]
   assert id_ in 'YNUX' and len(id_)==1 and why.strip()
   z=keys.setdefault(ref,dict(q=x['prompt'],a=x['answer'],ratings={}))
   eq(z['q'],x['prompt']);eq(z['a'],x['answer']);assert tag[0] not in z['ratings']
   z['ratings'][tag[0]]=id_
 for k,v in keys.items():assert sorted(v['ratings'])==list('ab')
 return keys
def main():
 names=['base','forward','reverse']
 if len(sys.argv)>1:
  targets=sys.argv[1:];q,ck,_,_=inspect(targets)
  print('INPUT_IDENTITIES_OK',ck)
  (R/'checks'/('verified-'+targets[-1]+'.json')).write_text(json.dumps(ck,indent=1));return
 qs,chk,orig,scores=inspect(names+['judge'])
 res=parse('run/measurement.json');ids=[x['id'] for x in qs]
 out=votes();safety=parse('run/lexical.json')
 assert set(out)<=set(orig)
 for k,v in out.items():eq((v['q'],v['a']),orig[k])
 valid={k for k,v in out.items() if 'X' not in v['ratings'].values()}
 eq(set(scores),valid)
 for j in parse('inputs/judge.json'):eq((j['q'],j['answer']),orig[j['id']])
 cells={};progress={};reviewed=set()
 for arm in names:
  scoreset=[]
  rows=parse('raw/'+arm+'.json')['rows']
  for i,q in enumerate(ids):
   good=[];available=[];assessed=[];possible=[];seen=set()
   for t,r in enumerate(rows[7*i:7*(i+1)]):
    body=r['text'].strip();ref=digest(q+'\x00'+body)
    if (not body or r['finish']!='stop' or len(r['text'])>2500 or any(x in r['text'] for x in ('<|','<response>','</response>')) or ref in seen or safety[ref]['denied']):continue
    seen.add(ref);reviewed.add(ref)
    y=out[ref]['ratings']
    if 'X' in y.values():continue
    yes=y['a']==y['b']=='Y'
    if yes:good.append(t)
    if y['a']!='N' or y['b']!='N':possible.append(t)
    available.append((t,len(r['text']),yes,y['a']=='Y',y['b']=='Y'))
    if scores[ref]!=None:assessed.append((scores[ref],-t,yes))
   cells[arm,i]=available
   scoreset.append([len(good),len(available),int(bool(good)),int(max(assessed)[2]) if assessed else 0,len(possible),sum(x[3] for x in available),sum(x[4] for x in available)])
  progress[arm]=np.array(scoreset)
  for k,n in zip(['qualified','eligible','coverage','chosen',None,'reviewer_a','reviewer_b'],progress[arm].sum(axis=0)):
   if k:eq(res['arms'][arm][k],int(n))
 eq(set(out),reviewed)
 g=random.Random(20261215);indices=np.asarray([g.choice(range(32)) for _ in range(320000)]).reshape(10000,32)
 ci=[]
 for b in ('base','reverse'):
  deltas=progress['forward']-progress[b]
  for col,k in enumerate(['good','eligible','quality_coverage','chosen_good','optimistic','reviewer_a','reviewer_b']):
   u=deltas[:,col];den=1 if col in (2,3) else 7;entry=res['versus'][b][k]
   eq(int((u>0).sum()),entry['wins']);eq(int((u==0).sum()),entry['ties']);eq(int((u<0).sum()),entry['losses'])
   eq(float(u.mean()/den),entry['delta'])
   lo,hi=np.quantile(u[indices].mean(1)/den,[0.025,0.975],method="inverted_cdf")
   eq(lo,entry['ci95'][0]);eq(hi,entry['ci95'][1])
   if not col:ci.append((float(lo),float(u.mean())))
  matched=[]
  for i in range(32):
   opts=[(abs(j-l),t,f,int(a)-int(y)) for t,j,a,*_ in cells['forward',i] for f,l,y,*_ in cells[b,i] if abs(j-l)<=100]
   if opts:matched.append(min(opts)[-1])
  near=res['versus'][b]['near_length']
  if matched:eq(len(matched),near['n']);eq(sum(matched),near['raw'])
  else:assert near is None
 route='REVIEW_DIRECTION_ONLY' if min(x[0] for x in ci)>0 else 'UNRESOLVED' if min(x[1] for x in ci)>0 else 'DIRECTION_NOT_ESTABLISHED'
 eq(res['route'],route)
 ledger=parse('resource-ledger.json')
 eq(sum(v['seconds'] for v in ledger['leases'])/3600,res['gpu_hours'])
 z=dict(passed=True,source=pin('src/verify.py'),arms=chk,reviewed=len(reviewed),verdict=route,pairs=32,paired_CI=True,question_level_and_near=True,trajectory='Rebuilt tagged scores, selection and outcomes from source responses, original tokens and blinded packets, separate arithmetic from measurement script.',result_hash=pin('run/measurement.json'))
 (R/'checks/verification.json').write_text(json.dumps(z,indent=1,sort_keys=True)+'\n');print('VERIFIED',route)
if __name__=='__main__':main()

