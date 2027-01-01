"""Double reconstruction. No model loaded. Compare serialized physical prompts, scores, re-ordering and hashes."""
from pathlib import Path
import sys,re,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
sys.path.insert(0,str(PP))
import pairprobe as pp
def render(q,a,b):
 tok=pp.tokenizer();enc=lambda v:tok.encode(v,add_special_tokens=False)
 spell=lambda v:json.dumps(v,ensure_ascii=False)
 control='Question: '+spell(q)+'\nPrior from question alone (if present):\n<@PRIOR@>\nResponse A: <@PAIR-A@>\nResponse B: <@PAIR-B@>\n'+pp.RUBRIC+'\n'+pp.PROMPT
 dialog=tok.apply_chat_template([{'role':'system','content':pp.SYSTEM},{'role':'user','content':control}],tokenize=False,add_generation_prompt=True)
 left,right=enc(spell(a)),enc(spell(b))
 width=max(len(left),len(right))
 out=[];present=[];rest=dialog
 for field,msg,span in [('<@PRIOR@>',[],128),('<@PAIR-A@>',left,width),('<@PAIR-B@>',right,max(1056,width))]:
  assert rest.count(field)==1
  head,rest=rest.split(field)
  tokens=enc(head)+msg
  out.extend(tokens+[tok.pad_token_id]*(span-len(msg)))
  present.extend([1]*len(tokens)+[0]*(span-len(msg)))
 end=enc(rest);out+=end;present+=[1]*len(end)
 code=hashlib.sha256(struct.pack('<'+'i'*len(out),*out)+bytes(present)).hexdigest()
 return code,out,present
def coords(ids):
 body=ids[:-1]if ids[-1]in (151643,151645)else ids
 tk=pp.tokenizer()
 txt=tk.decode(body,skip_special_tokens=False,clean_up_tokenization_spaces=False)
 hits=list(re.finditer(r'(?<!\w)Score (A|B):',txt))
 if len(hits)!=2 or [x.group(1)for x in hits]!=['A','B']:return None
 got=[]
 for hit in hits:
  rest=txt[hit.end():]
  before=len(rest)-len(rest.lstrip(' \t'))
  z=rest[before:]
  if not z or z[0]not in '012345':return None
  if len(z)>1 and not(z[1].isspace()or(z[1]in '.,;:!?)'and(len(z)==2 or not z[2].isdigit()))):return None
  n=hit.end()+before
  # Byte lengths for UTF-8 can differ from BPE piece lengths, so verify with decoded prefixes.
  idx=[i for i,w in enumerate(body)if w==15+int(z[0]) and
      tk.decode(body[:i],clean_up_tokenization_spaces=False)==txt[:n] and tk.decode(body[:i+1],clean_up_tokenization_spaces=False)==txt[:n+1]]
  if len(idx)!=1:return None
  got.append(idx[0])
 return tuple(got)
def rebuild():
 plan=readplan();src=R/'plans/match.jsonl'
 assert plan['bindings']==file(src)and plan['students']==file(seal_path('student'))and plan['protocol']==PROT
 layout={};kvs={}
 for rank in (0,1):
  p=judgepath(rank);srcpin=plan['shards'][str(rank)]
  assert file(p)==srcpin['sha256']
  count=0
  for row in rows(p):
   k=row['key'];assert k==row['sha']and k not in layout
   assert set(row)=={'key','ids','mask','cap','sha','kind'} and row['cap']==224 and row['kind']=='judge'
   # Keep compact buffers for exact comparison and for the separate check of judge receipts.
   layout[k]=(np.asarray(row['ids'],dtype='<i4').tobytes(),bytes(row['mask']))
   kvs[k]=(len(row['ids']),sum(row['mask']),rank);count+=1
  assert srcpin['n']==count
 tasks={x['key']:x['q']for x in load_tasks()if x['dataset']=='open'}
 ans={m:{t['key']:t for t in results_by(m,'open')}for m in MODELS+CONTROL}
 for name in MODELS:assert file(O/'gen'/f'{name}.jsonl')==read(V/'decoded.json')['panels'][name]['sha256']
 ordered=list(rows(src));assert len(ordered)==1836
 ref={(x,y,q)for q in tasks for x,y in MATCHES}
 calls=collections.Counter();identical=0
 for r in ordered:
  l,b,q=r['left'],r['right'],r['q'];ref.remove((l,b,q))
  a=ans[l][q]['text'];y=ans[b][q]['text']
  assert r['lsha']==th(a)and r['rsha']==th(y)
  if a==y:
   assert r['orders']==[];identical+=1
  else:
   assert len(r['orders'])==2
   for key,(c,d)in zip(r['orders'],[(a,y),(y,a)],strict=True):
    k,ids,mask=render(tasks[q],c,d)
    assert key==k and layout[k]==(np.asarray(ids,dtype='<i4').tobytes(),bytes(mask))
    calls[k]+=1
 assert not ref and len(calls)==len(layout)==plan['n']and sum(calls.values())==2*(1836-identical)
 assert identical==plan['counts'].get('identical',0)
 return ordered,ans,kvs,dict(physical=len(layout),logical=sum(calls.values()),reused=sum(calls.values())-len(layout),
     paired=1836,identical=identical,all_matched=True)
def reread(v,kvs):
 k=v['key'];n,live,rank=kvs[k]
 assert v['input_hash']==k and v['physical']==n and v['visible']==live and v['uuid']==UIDS[rank]
 assert v['kind']=='judge'and v['cap']==224 and v['kv_capacity']>=live+224
 ids=v['ids'];assert all(0<=t<152064 for t in ids)
 ids2=coords(ids)
 assert pp.read_marks(ids)==ids2 and v['valid']==(ids2 is not None)
 if ids2 is None:
  assert v['scores']==[]
  return None,None
 a=[];b=[]
 for pos,d in zip(ids2,v['scores'],strict=True):
  assert pos==d['index']and d['position']==n+pos-1
  raw=d['logits'];digit=ids[pos]-15
  assert digit==raw.index(max(raw)) and ids[pos]==d['argmax']
  z=math.fsum(math.exp(v-d['logsumexp'])for v in raw);second.same(z,d['Z']);assert 0<z<=1+1.e-9
  left=sc.expected(raw);right=second.utility(raw)
  second.same(left,right);second.same(left,d['u3'])
  a.append(left);b.append(right)
 return a,b
def judge(actor,ordered,ans,kvs):
 by=index_rows(actor);assert set(by)==set(kvs)
 readout={};nvalid=0;z=[];lengths=[];dirty=[];caps=0;two_checks=0
 for k,v in by.items():
  u,vv=reread(v,kvs);readout[k]=(u,vv);lengths.append(len(v['ids']));caps+=v['stop']=='CAP'
  if u is None:dirty.append(k)
  else:nvalid+=1;z.extend(x['Z']for x in v['scores'])
 outcome=[];summed=collections.Counter();low=1.;binary_limits=[]
 for entry in ordered:
  first,other,q=entry['left'],entry['right'],entry['q']
  x,y=ans[first][q],ans[other][q];orders=entry['orders']
  direct=readout[orders[0]] if orders else [None,None]
  backward=readout[orders[1]] if orders else [None,None]
  rec=sc.direction(x,y,direct[0],backward[0]);dual=second.route(x,y,direct[1],backward[1])
  if rec['raw']!=dual['raw'] and abs(rec['delta'])<1.e-12 and abs(dual['delta'])<1.e-12:
   # Record precision differences; never change primary results. Verify by a second T3 vector contraction.
   uv=[]
   for k in orders:
    ar=[]
    for score in by[k]['scores']:
     digit=np.array(score['logits']);weights=np.exp((digit-digit.max())/3)
     ar.append(float(np.arange(6,dtype='f8')@weights/weights.sum()))
    uv.append(ar)
   dual=second.route(x,y,*uv);binary_limits.append([q,first,other])
  second.same(rec,dual);two_checks+=1
  if orders and rec['score_valid']:
   f=direct[0][0]-direct[0][1];r=backward[0][1]-backward[0][0]
   flag='aligned' if f*r>0 else 'reversed' if f*r<0 else 'one_or_more_tie'
   second.same(rec['delta'],pp.gap(direct[0],backward[0])[0])
   summed[flag]+=1
  else:f=r=None;flag='same'if not orders else 'missing';summed[flag]+=1
  outcome.append(dict(judge=actor,**entry,**rec,d_ab=f,d_ba_oriented=r,agreement=flag))
 dest=O/'judges'/f'{actor}.jsonl';save_rows(dest,outcome)
 return dict(n=len(by),valid=nvalid,invalid_ids=dirty,cap=caps,rate=nvalid/len(by),tokens=sum(lengths),mean_tokens=statistics.fmean(lengths),
    min_z=min(z)if z else None,mean_z=statistics.fmean(z)if z else None,order_counts=dict(summed),checked=two_checks,fp_boundary=binary_limits,
    model_hash=model_pin(actor),sha256=file(dest),binding=file(seal_path(actor)))
def run():
 guard();protocol()
 ordered,ans,kvs,d=rebuild()
 print('blind ordered pairs verified',d,flush=True)
 results={}
 for actor in JUDGES:
  x=judge(actor,ordered,ans,kvs);results[actor]=x
  print(actor,x['valid'],x['n'],x['order_counts'],len(x['fp_boundary']),flush=True)
 dump(V/'judge.json',dict(layout=d,judges=results))
if __name__=='__main__':run()
