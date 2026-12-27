"""Admission and inventory only. Do not read external judgments or reviewer responses."""
import sys,unicodedata,collections,concurrent.futures,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
os.umask(0o077)
prior={T:'5ae00426a84e6e9f394f40f67cdc5401e00c40e5c24c844fed368cfb0deb0f89',X:'e6e06c6052bcf5323fc4ef291da883f8a9785daf756e961862f50e217709557c',H:'1685d150902ebf14677c5a23fc3e73bc586d184726f1b2998ef35174b4bbc73b',D:'be22f18671728c2d84dbe35f970d5d77ba8f9ba5018992330a784a35ac693070',G:'b5db8cd5ac1e841e30ca83678c6ae103f3fc09c7948caf2a058b83e1e258fcd3'}
def assets():
 priorfiles=read(X/'checks/assets.json')['files']
 files={}
 for name in ['M1','Mf1']:
  m=M/name;meta=read(m/'.done.json')
  assert meta['global_step']=={'M1':144,'Mf1':123}[name]
  for k in priorfiles:files[m/Path(k).name]=meta['files'][Path(k).name]
 def check(p):
  h=hfile(p);assert h==files[p],p
  return str(p.relative_to(P)),[h,p.stat().st_size,p.stat().st_mtime_ns]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:assets=dict(ex.map(check,files))
 write(R/'checks/assets.json',dict(files=assets,source='rebuild: 144 M1, 123 Mf1',n=len(assets)))
 print('assets',len(assets))
def norm(t):return ' '.join(unicodedata.normalize('NFKC',t).casefold().split())
def grams(q):
 t=norm(q).split()
 return set(zip(*[t[j:] for j in range(5)]))
def collect():
 pins={}
 def pin(p,h=None):
  v=hfile(p)
  if h:assert v==h,str(p)
  pins[str(p.relative_to(P))]=v
 for directory,z in prior.items():
  pin(directory/'SHA256SUMS',z)
  for s in (directory/'SHA256SUMS').read_text().splitlines():
   sig,name=s.split('  ',1);assert hfile(directory/name)==sig,(directory,name)
 for p in [X/'inputs/frame.json',X/'private/deny.json',H/'checks/ours.json',H/'results.json',H/'standalone/checks/restricted-hashes.json',G/'admission.json',D/'protocol.json',B/'src/run_chain.py',T/'checks/rows.json',LEX,s_sources['chat']]:pin(p)
 priorpins=read(T/'protocol.json')['bindings']
 for p,h in pins.items():
  if p in priorpins:assert priorpins[p]==h
 f=P/'tsr-diag-20261109/out/ours_sample.json';pin(f,priorpins[str(f.relative_to(P))])
 s=read(f);hundred=set(s['S100']);extra=set(s['S300'])-hundred;assert (len(hundred),len(extra))==(100,200)
 s0=read(X/'inputs/frame.json');assert set(int(i) for i in s0)<=hundred and len(s0)==57
 meta=read(H/'checks/ours.json');assert set(map(int,meta))==hundred|extra
 right=read(T/'checks/rows.json'); deny=set(read(X/'private/deny.json'))
 assert not read(X/'checks/review-restricted.json') and not read(X/'checks/audit-restricted.json')
 block=set(map(str,read(H/'results.json')['risk']))|set(read(H/'standalone/checks/restricted-hashes.json'))
 z=read(G/'admission.json')
 for k,h in z['inputs'].items():pin(B/'run'/k,h)
 for k,h in z['source'].items():pin(F/'src'/k,h)
 sys.path.insert(0,str(F/'src'))
 from score_validation import remove_invalid_candidates
 from length_pairing import select_first_distinct_pair as select
 ix=sorted(hundred|extra)
 def data(name):
  rows=read(root_data/f'iter1/1_{name}_judgement.json')
  return {i:remove_invalid_candidates(rows[i]) for i in ix}
 current,low,temp=map(data,('chosen','rejected','future'))
 def table(path):
  return collections.Counter((x['prompt'],x['chosen'][-1]['content'],x['rejected'][-1]['content']) for x in map(json.loads,(root_data/path/'train.json').read_text().splitlines()))
 d1,d2=map(table,('iter1/D1','iter1_future_tie_charcap_distinct/D2'))
 frame={};audit={};screen={};seen={};eligible_before=collections.Counter()
 for ix_ in sorted(hundred)+sorted(extra):
  i=str(ix_);p='old' if ix_ in hundred else 'extension'
  row=audit[i]=dict(panel=p)
  a,b,c=current[ix_],low[ix_],temp[ix_];q=a['prompt'];assert q==b['prompt']==c['prompt'] and digest(q)==meta[i]['q']
  row['q']=digest(q);q0=norm(q);g=grams(q)
  near=[k for k,(t,G0) in seen.items() if t==q0 or g and G0 and 5*len(g&G0)>=4*len(g|G0)]
  seen[i]=(q0,g);row['near']=near
  if p=='old' and i not in s0:row['status']='outside_locked_57';continue
  if near and p!='old':row['status']='duplicate_or_80pct_shingles';continue
  if i in block or digest(q) in deny:row['status']='prior_safety';continue
  z1=select(a,b,max_chosen_characters=2500);z2=select(a,b,c,max_chosen_characters=2500)
  if not(z1['valid'] and z2['valid']):row['status']='not_both_eligible';continue
  if not(z1['chosen_score']==z2['chosen_score']==5 and z2['chosen']['source']=='Mf'):row['status']='not_future_tie_5';continue
  assert z1['rejected']==z2['rejected']
  v={'B':z2['chosen']['text'],'H':z1['chosen']['text'],'R':z2['rejected']['text']}
  assert d1[q,v['H'],v['R']]>0 and d2[q,v['B'],v['R']]>0
  if v['H'].strip()==v['B'].strip():row['status']='duplicate_answer';continue
  eligible_before[p]+=1
  if p=='old':
   assert q==s0[i]['q'] and v['H']==s0[i]['draft']
   assert [digest(v[k]) for k in 'BHR']==[right[i][k] for k in ('D2','D1','negative')]
  extra_slot=next(((n,t) for n,t,s in zip(c['original_candidate_indices'],c['responses'],c['scores']) if s==5 and t.strip() and len(t)<=2500 and t.strip() not in {r.strip() for r in v.values()}),None)
  if extra_slot:v['S']=extra_slot[1]
  assert len({x.strip() for x in v.values()})==len(v)
  if any(digest(x) in deny for x in v.values()):row['status']='prior_hash';continue
  row['R_locked']=digest(v['R']);row['R_markup']=blocked(v['R'])
  if row['R_markup']:del v['R']
  if any(blocked(t) for t in [q,*v.values()]):row['status']='unsafe_markup_or_empty';continue
  screen[i]={k:scan(q,t) for k,t in v.items()}
  if any(t['historical'] or t['denied'] for t in screen[i].values()):row['status']='historical';continue
  row.update(status='pending_safety',hashes={k:digest(t) for k,t in v.items()},length={k:len(t) for k,t in v.items()},scores={k:z2['rejected_score'] if k=='R' else 5 for k in v},S_slot=extra_slot[0] if extra_slot else None,R_source=z2['rejected']['source'])
  frame[i]=dict(q=q,**v)
 for p in ('old','extension'):
  j={i:x for i,x in audit.items() if x['panel']==p}
  print(p,len(j),'before',eligible_before[p],collections.Counter(x['status'] for x in j.values()),'S',sum(k in j and 'S' in v for k,v in frame.items()))
 assert len(frame)>57
 print('maxchars',{k:max(len(v.get(k,'')) for v in frame.values()) for k in 'qBHSR'})
 print('topic flags',sum(any(w['topic'] or w['refusal'] for w in x.values()) for x in screen.values()))
 write(R/'checks/origins.json',pins)
 write(R/'private/initial.json',frame)
 write(R/'private/deny.json',sorted(deny))
 write(R/'checks/screen.json',screen)
 write(R/'checks/intake.json',audit)
if __name__=='__main__':(assets if sys.argv[1]=='assets' else collect)()

