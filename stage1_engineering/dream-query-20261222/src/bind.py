"""Input join and exact target-token cache check. No exposures or scores are sent as labels."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import ast,importlib.metadata,io
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
def safe_legacy():
 old(Y,'src/orig.py',False)
 assert pins[rel(Y/'src/orig.py')]=='1bf78259a2cab6a145a7dfc042445d08c590c5758d33fb61b5096074d4ce0ee1'
 sys.path.insert(0,str(Y/'src'))
 import orig
 assert Path(orig.__file__).resolve()==Y/'src/orig.py'
 pools,text,roles=orig.source()
 for k,v in orig.used.items():
  assert pins.get(k,v)==v
  pins[k]=v
 rows=[]
 ys=old(Y,'checks/scored-rows.json')
 direct=old(Y,'checks/bounds-independent.json')['direct_by_id']
 for y in ys:
  if y['role']!='old':continue
  i=y['i'];v=pools[i]['top']
  assert roles[i]=='old' and y['key']==[z['key'] for z in v] and y['g']==[z['grade'] for z in v]
  assert len(set(y['g']))>1 if y['run'] else len(set(y['g']))==1
  w=[]
  for z in v:
   q,a=text[i,z['key']]
   assert sha(a)==z['key'] and len(a)==z['chars'] and sha(q)==y['q']
   dr=direct.get(i,{}).get(z['key'])
   if dr:assert dr['grade']==z['grade']
   w.append(dict(token=z['key'],answer=sha(a),L=len(a),grade=z['grade'],slot=z['slot'],direct=dr['outcome'] if dr else None))
  rows.append(dict(i=i,q=sha(q),case='same',kind='all5' if y['all5'] else 'some_lower',R=y['R'],items=w,scored=y['run'],default=0))
 assert len(rows)==138 and sum(t['scored'] for t in rows)==71 and sum(t['R']!=None for t in rows)==137
 return rows,text
def safe_fresh():
 reserve=old(Y,'checks/reserve-rows.json')
 q0=old(F,'inputs/questions.json')
 denied=set(old(F,'checks/ballots.json')['all_risk'])
 qs={v['id']:v['q'] for v in q0 if v['id'] not in denied}
 assert len(qs)==459 and len(denied)==21
 raw={v['id']:v for v in old(F,'inputs/judge.json') if v['root'] in qs}
 safe=old(F,'checks/safety.json')
 assert safe['complete'] and safe['jobs_hash']==pins[rel(F/'inputs/judge.json')]
 top=old(F,'run/order.json')
 seq=old(F,'run/walk.json')['visited']
 votes=old(F,'run/votes.json')
 scores={t['key']:t['score'] for t in old(F,'run/scores.json') if t['root'] in qs}
 buckets=defaultdict(dict)
 for y in old(F,'run/slots.json'):
  if y['root'] in qs and y['excluded'] is None:buckets[(y['root'],y['arm'])][y['slot']]=y
 rows=[];text={}
 for v in sorted(reserve,key=lambda t:t['root']):
  i=v['root'];q=qs[i];items=[]
  for arm,dkey,jkey in [('h','first','default'),('b','later','next')]:
   r=buckets[i,arm];k=max((r[z]['key']for z in sorted(r) if scores[r[z]['key']] is not None),key=lambda a:scores[a],default=None)
   assert k==top[i][arm]['first']==v['keys'][dkey]
   if k is None:
    assert v[jkey]=='-' and not r
    items.append(None)
    continue
   assert scores[k]==5 and k==seq[i][arm][0] and k in votes
   j=raw[k];a=j['answer']
   slot=next(t for t in r.values() if t['key']==k)
   assert j['root']==i and j['q']==q and k==sha(i+'\0'+a.strip()) and slot['sha']==sha(a) and slot['chars']==len(a)<=2500
   grade={'YY':'Y','NN':'N'}.get(''.join(votes[k]),'U')
   assert grade==v[jkey] and 'X' not in votes[k]
   items.append(dict(token=k,answer=sha(a),L=len(a),grade=grade,slot=slot['slot']))
   text[i,k]=(q,a)
  need=all(items) and (v['next']!=v['default'] or v['next']=='U')
  if all(items):assert items[0]['token']!=items[1]['token']
  rows.append(dict(i=i,q=sha(q),kind=v['kind'],case='cross',items=items,scored=bool(need),default=1 if items[1] else (0 if items[0] else None)))
 assert len(rows)==459 and sum(t['scored'] for t in rows)==123
 return rows,text
def tokenizers():
 import transformers,torch
 a=old(Y,'checks/assets.json')
 assert a['model']==rel(M) and a['passed']
 for k,l in a['files'].items():
  path=M/k
  assert list((path.stat().st_size,path.stat().st_mtime_ns))==l
  if k.endswith('json'):assert hfile(path)==a['sha'][k]
 v={k:importlib.metadata.version(k) for k in ('torch','transformers','tokenizers','numpy')}
 v['torch_dist']=v['torch'];v['torch']=str(torch.__version__)
 assert v['torch']==a['torch'] and v['transformers']==a['transformers']
 write('checks/assets.json',dict(files=a['files'],sha=a['sha'],versions=v,method='prior full hashes, matched byte sizes and nanosecond mtimes, freshly rehashed JSON',model=rel(M)))
 tok=transformers.AutoTokenizer.from_pretrained(M,local_files_only=True,trust_remote_code=False)
 assert (tok.bos_token_id,tok.eos_token_id)==(128000,128001)
 f=B/'src/frozen/src/build_pairs.py';pins[rel(f)]=hfile(f)
 assert pins[rel(f)]=='2fcf35d511bf816c13c2049060652cf53a2940f30482b873a6c546a9cbd99b1e'
 sy=next(ast.literal_eval(x.value) for x in ast.parse(f.read_text()).body if isinstance(x,ast.Assign) and getattr(x.targets[0],'id','')=='SYS')
 return tok,sy
def render(t,sy,q,a):
 assert 0<len(a)<=2500 and q.strip() and all(u not in a and u not in q for u in ('<|','|>','\0'))
 def apply(xx):
  text=t.apply_chat_template(xx,tokenize=False,add_generation_prompt=False)
  f=t(text,return_offsets_mapping=True,add_special_tokens=False)
  return text,f.input_ids,f.offset_mapping
 base,pre,po=apply([sy,dict(role='user',content=q)])
 end,ans,ao=apply([dict(role='assistant',content=a)])
 assert base.endswith(q+t.eos_token+'\n') and end=='<|assistant|>\n'+a+t.eos_token+'\n'
 assert pre[-2:]==[128001,198] and ans[-2:]==[128001,198]
 qs=len(base)-len(q+t.eos_token+'\n');at=len('<|assistant|>\n')
 cutoff=max(0,len(pre)-512);prefix=[128000]+pre[cutoff:];suffix=ans+[128001]
 query=[1+k-cutoff for k,(l,r) in enumerate(po) if k>=cutoff and r>qs and l<qs+len(q)]
 target=[k for k,(l,r) in enumerate(ao) if r>at and l<at+len(a)]
 assert query==list(range(query[0],len(prefix)-2)) and target==list(range(target[0],len(ans)-2))
 assert all(0<=j<128000 for j in [prefix[m] for m in query]+[ans[m] for m in target])
 assert target[0]>=3 and target[-1]==len(ans)-3
 # Score only tokens covering answer text, including any fused whitespace at the boundary.
 left=prefix+ans[:target[0]]
 body=ans[target[0]:-2];assert body and len(left+body)+3<=2048
 qids=prefix[query[0]:query[-1]+1]
 return dict(prefix=prefix,suffix=suffix,left=left,body=body,qoffset=[query[0],query[-1]+1],
             qids=qids,trim=cutoff,qfusion=int(po[cutoff+query[0]-1][0]<qs),afusion=int(ao[target[0]][0]<at))
def triplet(q,y):
 seen={tuple(q[j:j+3])for j in range(len(q)-2)}
 idx=set()
 for j in range(len(y)-2):
  if tuple(y[j:j+3]) in seen:idx.update(range(j,j+3))
 return sorted(idx)
def build():
 tok,sysmsg=tokenizers()
 controls=old(G,'inputs/questions.json')
 rows,text=safe_legacy()
 z,tt=safe_fresh();rows+=z;text.update(tt)
 seen={};counts={}
 banks={}
 for src in [H,L,T]:
  layout=old(src,'inputs/layouts.json');banks[src]=layout
  nr=0
  for i,v in layout.items():
   for j,d in enumerate(v['candidates']):
    fingerprint=sha(canon([v['prefix'],d['suffix']]))
    if fingerprint not in seen:seen[fingerprint]=(src,i,j)
    nr+=1
  counts[src.name]=nr
 print('previous',counts,len(seen),flush=True)
 hist={y['id']:y for y in old(H,'raw/M1.json')['rows']}
 slots={};records={};group={};canary=None
 def register(z,blank,kind):
  p=z['left'];y=z['body'];k=len(p)
  start,stop=z['qoffset']
  seq=p+y[:-1]
  idx=[t for t in range(len(seq)) if not blank or not start<=t<stop]
  sel=[seq[t]for t in idx]
  n0=len(sel)-len(y)+1
  assert sel[n0:]==y[:-1] and idx[n0-1]==k-1 and idx[-1]<2048
  key=sha(canon([sel,idx,n0]))
  if key not in slots:
   slots[key]=dict(ids=sel,pos=idx,n0=n0,targets=[],phase=kind)
  v=slots[key]
  assert v['phase']==kind and v['ids']==sel and v['pos']==idx and v['n0']==n0
  if y not in v['targets']:v['targets'].append(y)
  return dict(uid=key,index=v['targets'].index(y))
 ctr={}
 for name,v in sorted(controls.items()):
  ctr[name]={}
  for which in ('A','B'):
   q=v['questions'][which];pair={}
   for a in ('A','B'):
    m=render(tok,sysmsg,q,v[a])
    assert len(m['body'])==1 and not m['trim'] and not (m['afusion'] or m['qfusion'])
    pair[a]=dict(full=register(m,False,'control'),blind=register(m,True,'control'),n=1)
   for k in ('full','blind'):assert pair['A'][k]['uid']==pair['B'][k]['uid'] and pair['A'][k]!=pair['B'][k]
   ctr[name][which]=pair
 assert len(ctr)==64
 missing=[];verify_archive={};diag=Counter()
 for r in sorted(rows,key=lambda w:w['i']):
  if not r['scored']:continue
  i=r['i']
  for item in r['items']:
   k=item['token'];q,a=text[i,k]
   assert sha(a)==item['answer'] and sha(q)==r['q']
   m=render(tok,sysmsg,q,a)
   uid=sha(canon([m['prefix'],m['suffix']]))
   note=dict(i=i,k=k,n=len(m['body']),tq=len(m['qids']),trim=m['trim'],qfusion=m['qfusion'],afusion=m['afusion'],
             body_offset=len(m['left'])-len(m['prefix']),qspan=m['qoffset'],layout=uid,query_ids=sha(canon(m['qids'])),
             copy=triplet(m['qids'],m['body']),body=sha(canon(m['body'])))
   if uid in seen:
    d,idx,j=seen[uid]
    assert r['case']=='same' and d==H and i==idx
    z=banks[H][i];case=z['candidates'][j]
    assert case['suffix']==m['suffix'] and z['prefix']==m['prefix'] and case['answer']==item['answer'] and case['untrimmed']==len(m['suffix'])
    a0=sum(len(v['suffix']) for v in z['candidates'][:j])+note['body_offset']
    p='raw/M1/'+i+'.npz'
    if p not in verify_archive:
     verify_archive[p]=hfile(d/p)
     assert verify_archive[p]==hist[i]['archive']==tables[H][p]
     pins[rel(d/p)]=verify_archive[p]
    note['full']=dict(archive=rel(d/p),start=a0)
    if not canary and len(m['body'])>24 and not m['trim']:
     canary=dict(row=len(records),ref=register(m,False,'bridge'),archive=note['full'],len=len(m['body']),slot=j,
                 layout_cap=z['cap'],pool_size=len(z['candidates']))
   else:
    assert r['case']=='cross'
    note['full']=register(m,False,'development')
   note['blind']=register(m,True,'development')
   records[len(records)]=note
   item['ref']=len(records)-1
   diag.update({r['case']:1,'trimmed':int(m['trim']>0),'qfusion':m['qfusion'],'afusion':m['afusion']})
   if not m['trim']:diag['notrim']+=1
 assert len(records)==697 and len(verify_archive)==71 and canary and diag['same']==451
 whitelist=[];phase=Counter();n=0;ma=0
 for uid,w in sorted(slots.items(),key=lambda kv:sha('sequence/'+kv[0])):
  assert all(len(z)==1+len(w['ids'])-w['n0'] for z in w['targets'])
  assert w['ids'] and len(w['ids'])==len(set(w['pos'])) and max(w['ids'])<128256
  whitelist.append(dict(uid=uid,phase=w['phase'],pin=sha(canon(w))))
  phase[w['phase']]+=1;n+=len(w['ids']);ma=max(ma,len(w['ids']))
 whitelist.sort(key=lambda z:('control','bridge','development').index(z['phase']))
 # The unscored homogeneous rows are retained in the denominator; no model input is allocated to them.
 for r in rows:
  if not r['scored']:assert len({z['grade'] for z in r['items'] if z})<=1
 digests={}
 for nfile,obj in [('inputs/sequences.json',slots),('inputs/jobs.json',whitelist),('inputs/flips.json',ctr),('private/rows.json',rows),('private/map.json',list(records.values())),('private/bridge.json',canary)]:
  digests[nfile]=write(nfile,obj,pretty=False)
 data=dict(sources=pins,archive_layout_entries=counts,archive_unique=len(seen),reused_orig_rows=len(verify_archive),reused=diag['same'],control_sources=len(controls),asset=hfile(R/'checks/assets.json'),
          jobs=phase,maximum=ma,all_tokens=n,layouts=diag,bindings=digests)
 write('checks/binding.json',data)
 print(canon({k:v for k,v in data.items() if k not in ['bindings','sources']}))
if __name__=='__main__':build()
