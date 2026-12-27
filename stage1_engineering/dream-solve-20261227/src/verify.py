"""Read the native completions and raw token IDs independently, never running a model."""
from pathlib import Path
import json,os,sys,re,hashlib,math,collections
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
from tokenizers import Tokenizer
from scipy.stats import binomtest
import numpy as np
R=Path(__file__).resolve().parents[1];P=R.parent.parent;S=R.parent/'dream-signal-20261227'
def H(b):return hashlib.sha256(b).hexdigest()
def L(p,h=None,parse=True):
 b=(R/p).read_bytes()
 if h is not None:assert H(b)==h,p
 return json.loads(b)if parse else b
lock='c6e441cc6ce4b42d59256faa3ee371050024cb4229b2cb2d4548f0c5503769f0'
protocol=L('protocol.json',lock)
assert L('freeze.json')['sha256']==lock
for k,h in protocol['bindings'].items():L(k,h,False)
previous=L(S/'protocol.json',protocol['upstream'])
def legacy(k):return L(S/k,previous['bindings'][k])
spec=legacy('inputs/definition.json')
token=Tokenizer.from_file(str(P/spec['model']/'tokenizer.json'))
def decode(ids):return token.decode(ids,skip_special_tokens=False)
def save(k,x):
 p=R/k;u=(json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n').encode()
 if p.exists():assert L(k,parse=False)==u
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(u)
def solve_question(t):
 # Invert the numeric identity, or use the binding and a numerical comparison.
 lines=t.split('\n')
 ns=list(map(int,re.findall('[0-9]+',t)))
 if t.startswith('Compute'):
  return str(sum(ns)),sum(sum(int(str(h)[j])for h in ns)>9 for j in [1,2])>0
 if t.startswith('How many'):
  a,b=ns
  return str(a-b),any(x<y for x,y in zip(str(a)[1:],str(b)[1:]))
 if t.startswith('Each box'):
  for n,mark in re.findall(r'Box ([0-9]+) has mark ([A-Z])',t):
   if int(n)==ns[-1]:return mark,None
  raise AssertionError
 lo,hi=re.findall(r'under ([A-Z])',t)
 assert 'Score: 'in t
 return (lo if ns[0]>ns[1] else hi),None
def candidate(t,ended,numeric):
 if not ended:return None
 t=t.rstrip().rstrip('!.*` \r\t\n')
 if not t:return None
 i=len(t)-1
 if numeric:
  while i>=0 and t[i] in '0123456789':i-=1
  z=t[i+1:]
  if not (1<=len(z)<=3)or str(int(z))!=z:return None
 else:
  if t[i]not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':return None
  z=t[i];i-=1
 if i>=0 and t[i]not in '=`*:'and not t[i].isspace():return None
 return z
truth=legacy('private/controls.json')
idx=L('private/key.json');jobs=L('inputs/jobs.json')
assert set(idx)==set(truth) and len(idx)==64
uids=set();params={}
for k,bindings in idx.items():
 for a,key in enumerate(bindings):
  assert key not in uids;uids.add(key)
  msg=jobs[key]['ids']
  assert H(json.dumps(msg,separators=(',',':')).encode())==key
  assert jobs[key]['cap']==64
  p='<|begin_of_text|><|system|>\n'+spec['system']+'<|end_of_text|>\n<|user|>\n'
  s='<|end_of_text|>\n<|assistant|>\n'
  rendered=decode(msg)
  assert rendered.startswith(p)and rendered.endswith(s)
  q=rendered[len(p):-len(s)]
  v,exchange=solve_question(q)
  assert q==truth[k]['questions'][a] and v==truth[k]['answers'][a]
  params[key]=(k,a,v,exchange)
assert uids==set(jobs)and len(params)==128
if '--static'in sys.argv:print('128 prompt and truth identities checked');sys.exit(0)
res=L('summary.json');raw=L('raw/outputs.json',res['raw'])
assert raw['protocol']==lock and not raw['training'] and raw['uuid']==None
assert len(raw['receipts'])==2
prior=L(S/'summary.json',res['control'])
pairs=L(S/'checks/sources.json',prior['rows'])
by=collections.defaultdict(dict);allrows=[];stats=collections.Counter()
for j in range(2):
 part=f'raw/part-{j}.json';block=L(part,raw['receipts'][part])
 w=block['witness'];assert w['diff']<=.005 and w['argmax_equal']and 0<=w['index']<64
 path=f'raw/first-{j}.npy';L(path,block['first'],False)
 v=np.load(R/path,allow_pickle=False);assert v.shape==(64,128256)and np.isfinite(v).all()
 keys=sorted(jobs,key=lambda u:(jobs[u]['ids'],u))[j*64:j*64+64]
 assert keys==[r['uid']for r in block['rows']]
 for row,vote in zip(block['rows'],v.argmax(1).tolist(),strict=True):
  key=row['uid'];generated=row['gen'];end=generated[-1]==128001
  assert vote==generated[0]and len(generated)<=64 and (end or len(generated)==64)
  assert 128001 not in generated[:-1] and row['finish']==('stop'if end else 'length')
  text=decode(generated[:len(generated)-int(end)])
  assert H(text.encode())==row['hash'] and text==row['text']
  k,a,correct,swap=params[key];wrong=truth[k]['answers'][1-a]
  atom=candidate(text,end,correct.isnumeric())
  possible=set(re.findall(r'[a-zA-Z0-9_]+',text))
  also=(correct in possible and wrong in possible)
  value='missing' if atom==None else'correct' if atom==correct else'wrong' if atom==wrong else'outside'
  by[k][a]=dict(uid=key,stop=end,value=atom,choice=value,win=atom==correct,check=pairs[k]['native']['each'][a],both=also,exact=bool(atom and atom==text.strip()),carry_or_borrow=swap)
  stats['generated']+=len(generated);stats['tied_steps']+=block['multi'][len(allrows)%64]
  stats['eos']+=int(end);allrows.append(row)
assert raw['rows']==allrows and len(allrows)==128 and stats['generated']==res['output_tokens']
judgments=L('checks/decisions.json',res['per_source'])
for k,t in by.items():
 assert judgments[k]['views']==[t[0],t[1]]
def contrast(rows,u,v,want):
 sets=[set(k for k in rows if rows[k][field])for field in [u,v]];a,b=sets
 n=len(a^b);p=binomtest(len(b-a),n,alternative='greater').pvalue if n else 1.
 assert [len(a),len(b),len(b-a),len(a-b),len(b&a),len(rows)-len(a|b)]==[want[k]for k in ['start','end','gain','loss','kept','neither']]
 assert abs(p-want['p'])<1e-12
for group,rec in res['groups'].items():
 pool=[g for g,v in truth.items()if group=='all' or group in (v['domain'],v['kind'])]
 table={(g,k):by[g][k]for g in pool for k in [0,1]};views=list(table.values())
 assert rec['sources']==len(pool) and rec['questions']==len(views)
 for name,f in [('readable',lambda v:v['value']!=None),('correct',lambda v:v['win']),('stopped',lambda v:v['stop']),('exact',lambda v:v['exact']),('exact_correct',lambda v:v['exact']and v['win']),('usable_wrong',lambda v:v['choice']=='wrong'),('missing',lambda v:v['choice']=='missing'),('other',lambda v:v['choice']=='outside'),('dual_mentions',lambda v:v['both']),('no_foil_wins',lambda v:v['win']and not v['both'])]:
  assert sum(map(f,views))==rec[name]
 summary={k:{f:all(t[f]for t in by[k].values())for f in ['win','check']}for k in pool}
 assert rec['lower']==sum(x['win']for x in summary.values()) and rec['upper']==sum(all(w['choice']in ('correct','missing')for w in by[k].values())for k in pool)
 assert rec['both_strict']==sum(all(w['win']and w['exact']for w in by[k].values())for k in pool)
 contrast(table,'check','win',rec['per_question']);contrast(summary,'check','win',rec['vs_check'])
g=res['groups'];dom=[g['math'],g['rule']];out=g['all']['vs_check']
valid=(g['all']['readable']>=122 and all(h['readable']>=61 for h in dom)and prior['conditions']['instrument'])
passes=(all(h['lower']>=max(22,h['vs_check']['start']) for h in dom)and out['end']>out['start'] and out['p']<=.05)
route=('STOP_INSTRUMENT'if not valid else 'REVIEW_ONLY' if passes else'STOP_SOLVE_CONTENT')
assert route==res['decision']
save('checks/independent.json',dict(verified=True,raw_hash=res['raw'],status=route,readouts=128,comparisons=14,first_logits=128*128256,protocol=lock,stats=stats))
print(route,stats)
