"""Read only legacy S100/S300 X6 evidence, never contact a service. No text written."""
import json,ast,sys,hashlib,math,collections
from pathlib import Path
R=Path(__file__).resolve().parents[1];P=R.parents[1]
D=P/'tsr-diag-20261109'; O=D/'out'; A=P/'tsr-collab-qst137-20261108'
tpl=P/'engineering/judge-stage1-20261119/resources/alpaca_eval_clf.txt'
differences=[];pins={}; used={}; missing=collections.Counter(); models=collections.Counter()
sha=lambda b:hashlib.sha256(b).hexdigest()
def fetch(f):
 b=f.read_bytes();pins[str(f.relative_to(P))]=sha(b);return b.decode()
def get(f):return json.loads(fetch(f))
def seq(v):return ast.literal_eval(v) if type(v)==str else v
def text(x):
 if isinstance(x,str):
  try:v=ast.literal_eval(x)
  except Exception:return x
 else:v=x
 if isinstance(v,list):
  for a in reversed(v):
   if isinstance(a,dict) and a.get('role')=='assistant':return a['content']
 return x if type(x)==str else str(x)
def write(f,obj):
 f=R/f;b=json.dumps(obj,sort_keys=True,indent=1,ensure_ascii=False,allow_nan=False)+'\n'
 if f.exists():assert f.read_text()==b
 else:f.write_text(b)
T=fetch(tpl)
assert sha(T.encode())=='784227e6dc2832fc08c43d2c8ea3a308e7523780187a1aaad2f85e30bac85f62'
def one(tag,q,a,b):
 model={'4o':'gpt-4o-2024-08-06','mini':'gpt-4o-mini-2024-07-18'}[tag]
 msg=T.replace('{instruction}',q).replace('{output_1}',a).replace('{output_2}',b)
 sysmsg,usermsg=msg.split('<|im_start|>user',1)
 m=[dict(role='system',content=sysmsg.replace('<|im_start|>system','').replace('<|im_end|>','').strip()),dict(role='user',content=usermsg.replace('<|im_end|>','').strip())]
 k=hashlib.sha1(json.dumps([model,m,1,True],ensure_ascii=False).encode()).hexdigest()
 f=D/'cache'/tag/(k+'.json')
 if not f.is_file():return None
 data=f.read_bytes();used[tag+'/'+k]=sha(data);r=json.loads(data)
 models[r['model']]+=1
 t=lambda s:sum(math.exp(u['logprob']) for u in r['top'] if u['token'].strip()==s)
 p,z=t('m'),t('M');assert p+z>0
 return p/(p+z),k
def readrow(tag,q,w,b):
 if w.strip()==b.strip():return {'W':0.0,'identical':True}
 x=one(tag,q,w,b);y=one(tag,q,b,w)
 if x is None or y is None:return None
 f=x[0];r=1-y[0]
 return dict(W=f+r-1,p_fwd=f,p_rev=r,identical=False,keys=[x[1],y[1]])
def build(group):
 ours=group=='ours';pfx='ours_' if ours else ''
 fd=A/('ours/x/pipeline_data/iter1' if ours else 'work')
 smp=get(O/(pfx+'sample.json'));ref=get(O/(pfx+'x6_raw.json'))
 d2=[json.loads(s) for s in fetch(fd/('D2/train.json' if ours else 'rebuilt_ge_keep/train.json')).splitlines() if s.strip()]
 neg,cur=[get(fd/('1_'+s+'_judgement.json')) for s in ['rejected','chosen']]
 assert len(d2)==len(neg)==len(cur)==5000
 assert set(smp['S100'])<=set(smp['S300'])
 output=[]
 for tag,filt,n in [('4o','S100',100),('mini','S300',300)]:
  assert set(smp[filt])==set(map(int,ref['res'][tag])) and len(smp[filt])==n
  for i in smp[filt]:
   d=d2[i];q=d['prompt'];w=text(d['chosen']);b=text(d['rejected'])
   assert q==cur[i]['prompt']==neg[i]['prompt']
   a,c=[seq(x[i]['responses']) for x in (neg,cur)]
   u,v=[[s if s is not None and 0<=s<=5 else None for s in seq(x[i]['scores'])] for x in (neg,cur)]
   assert len(a)==len(c)==7 and 0<len(u)<=7 and 0<len(v)<=7
   pool=list(zip(a,u))+list(zip(c,v))
   minimum=min((s for t,s in pool if s is not None),default=None)
   lower=lambda t:t if t is not None else 99
   higher=lambda t:t if t is not None else -1
   nearest=lambda l:min(l,key=lambda t:abs(len(w)-len(t)))
   choices={'P0':b,'P1':c[min(range(len(v)),key=lambda j:lower(v[j]))],'P2':a[max(range(len(u)),key=lambda j:higher(u[j]))],'P3':nearest([t for t,s in pool]),'P4':max([t for t,s in pool if s==minimum],key=len),'oldmin':a[min(range(len(u)),key=lambda j:lower(u[j]))],'oldnear':nearest(a),'curnear':nearest(c)}
   def src(t):
    found=[k for k,ar in [('0',a),('1',c)] if any(t.strip()==s.strip() for s in ar)]
    return ''.join(found) or '?'
   trow=dict(idx=i,chain=group,tag=tag,question=sha(q.encode()),positive=sha(w.strip().encode()),L=len(w),score_slots=[len(u),len(v)],obs={})
   assert len(w)==ref['lens'][str(i)]['chosen']
   memo={}
   for key,t in choices.items():
    if t not in memo:memo[t]=readrow(tag,q,w,t)
    data=memo[t]
    if key[0]=='P':
     raw=ref['res'][tag][str(i)][key]
     assert raw and data is not None,(group,tag,i,key)
     assert raw['identical']==data['identical'] and len(t)==ref['lens'][str(i)][key]
     assert raw['W']==(0.0 if raw['identical'] else raw['p_fwd']+raw['p_rev']-1)
     if any(abs(data[lk]-raw[lk])>1e-12 for lk in ['W','p_fwd','p_rev'] if lk in data):
      differences.append(dict(chain=group,tag=tag,idx=i,rule=key,same=[kk for kk,tt in choices.items() if tt==t and kk.startswith('P')],via_cache=data,original=raw))
     data={**data,**raw}
    if data is None:missing[group+'/'+tag+'/'+key]+=1
    trow['obs'][key]=dict(source=src(t),negative=sha(t.strip().encode()),dL=len(w)-len(t),reading=data)
   output.append(trow)
 return output
if __name__=='__main__':
 for s in ['ours','common','items','judge','x6_analyze','x4_audit','x6_run']:fetch(D/'src'/(s+'.py'))
 for s in ['PREREG_6','PREREG_8']:fetch(P/'repivot-r19/writing/continuation-diag-prereg'/(s+'.md'))
 refs=get(O/'x6_readout.json')
 combined=[]
 for group in ['ours','collab']:
  rows=build(group);combined.extend(rows)
  for tag in ['4o','mini']:
   rr=[x for x in rows if x['tag']==tag]; n=len(rr)
   print(group,tag,n,'unique prompts',len(set(r['question'] for r in rr)), 'P0 sources',collections.Counter(r['obs']['P0']['source'] for r in rr))
   for k in ['P0','P1','P2','P3','P4']:
    r0=refs[group+'_'+tag]['block'][k];vals=[x['obs'][k]['reading']['W'] for x in rr]
    assert r0['n']==n and abs(r0['W_mean']-sum(vals)/n)<1e-10
    assert abs(r0['band'][0]-sum(.1<=v<=.6 for v in vals)/n)<1e-10
 print('mismatch',len(differences))
 write('checks/variants.json',differences)
 print('receipts',len(used),'unobserved pairs',dict(missing),'calls with repetition',models)
 write('row-hashes.json',combined)
 write('checks/bindings.json',dict(cache=used,documents=pins,missing=missing,models=models,n=len(combined)))

