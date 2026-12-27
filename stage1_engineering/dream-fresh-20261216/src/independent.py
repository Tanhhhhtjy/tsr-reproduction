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
  jobs=parse('inputs/judge.json')[int(arm[1])::4] if arm.startswith('j') else [dict(id=q['id'],q=q['q'],slot=i,seed=int(digest('dream-fresh-20261216|%s|%s'%(q['id'],i))[:8],16)%2147483647) for q in questions[int(arm[1])::4] for i in range(7)]
  eq(len(jobs),len(r['rows']));eq(r['n'],len(jobs))
  mode='eval' if arm.startswith('j') else 'chat'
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
