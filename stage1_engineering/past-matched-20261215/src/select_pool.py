"""CPU-only. Use D2 by row, untouched S300-S100 in the sense of the last pair reviews only."""
import os,sys,json,hashlib,ast,collections,unicodedata
from pathlib import Path
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
prev=E/'past-endpoints-20261215';archive=P/'tsr-collab-qst137-20261108';old=E/'past-blind-20261215'
os.umask(0o077)
def sha(s):return hashlib.sha256(s.encode() if type(s)==str else s).hexdigest()
def pin(f):return sha(f.read_bytes())
def get(f):return json.loads(f.read_bytes())
def store(f,r):
 s=json.dumps(r,ensure_ascii=False,sort_keys=True,indent=1)+'\n'
 if f.is_file():assert f.read_text()==s
 else:f.write_text(s)
def norm(s):return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
def unpack(s):return ast.literal_eval(s) if isinstance(s,str) else s
def select(chain):
 main=chain=='ours';fd=archive/('ours/x/pipeline_data/iter1' if main else 'work')
 files=[fd/('D2/train.json' if main else 'rebuilt_ge_keep/train.json'),fd/'1_rejected_judgement.json',fd/'1_chosen_judgement.json',P/'tsr-diag-20261109/out'/('ours_sample.json' if main else 'sample.json')]
 pins=get(prev/'checks/bindings.json')['documents']
 for f in files:assert pin(f)==pins[str(f.relative_to(P))]
 d2=[json.loads(s) for s in files[0].read_text().splitlines() if s.strip()]
 m0,m1,sample=map(get,files[1:]);ref={z['idx']:z for z in get(prev/'row-hashes.json') if z['chain']==chain and z['tag']=='mini'}
 assert set(ref)==set(sample['S300']) and set(sample['S100'])<set(ref)
 avoid={norm(d2[i]['prompt']) for i in sample['S100']}
 data={}; prompts={};seen=set()
 for i in sorted(set(sample['S300'])):
  r=d2[i];q=r['prompt'];assert q==m0[i]['prompt']==m1[i]['prompt'] and ref[i]['question']==sha(q)
  w=next(x['content'] for x in reversed(unpack(r['chosen'])) if x['role']=='assistant')
  assert ref[i]['positive']==sha(w.strip()) and len(w)==ref[i]['L']
  key=str(i);panel='old' if i in sample['S100'] else 'secondary'
  blocked=panel=='secondary' and norm(q) in avoid|seen
  if panel=='secondary':seen.add(norm(q))
  row=dict(i=i,panel=panel,blocked=blocked,q=sha(q),g=sha(w),L=len(w))
  full=dict(q=q,g=w)
  for lab,pool in [('a',m0),('b',m1)]:
   cand=unpack(pool[i]['responses']);assert len(cand)==7
   ranks=sorted([(abs(len(w)-len(t)),j,t) for j,t in enumerate(cand) if t.strip() and t.strip()!=w.strip()])
   if not ranks:
    row[lab]=dict(slot=None,delta=None,gap=None,hash=None,same_norm=False,multiple=0,qual=False,len=None,tied=0)
    full[lab]=""
    continue
   gap,j,t=ranks[0]
   row[lab]=dict(slot=j,delta=len(w)-len(t),gap=gap,hash=sha(t),same_norm=norm(w)==norm(t),multiple=sum(d<=100 for d,_,_ in ranks),qual=gap<=100,len=len(t),tied=sum(d==gap for d,_,_ in ranks))
   full[lab]=t
  row['common']=full['a'].strip()==full['b'].strip()
  row['nearest']=min(['a','b'],key=lambda x:row[x]['gap'] if row[x]['gap']!=None else 1e12)
  row['set']=''.join(l for l in 'ab' if row[l]['qual']) or 'none'
  data[key]=row
  if main and panel=='secondary' and not blocked and row['set']!='none':prompts[key]=full
 return data,prompts
def counts(data):
 out={}
 for group in ['all','old','secondary']:
  raw=[v for v in data.values() if group=='all' or group==v['panel']]
  rows=[v for v in raw if not v['blocked']]
  out[group]=dict(total=len(raw),blocked=len(raw)-len(rows),shape=collections.Counter(z['set'] for z in rows),same_comp=sum(z['set']=='ab' and z['common'] for z in rows),near_same=sum(z[l]['qual'] and z[l]['same_norm'] for z in rows for l in 'ab'),pairable=sum(z['set']!='none' for z in rows),both_distinct=sum(z['set']=='ab' and not z['common'] for z in rows),source=collections.Counter(z['nearest'] for z in rows if z['set']!='none'),at2500=collections.Counter(''.join(l for l in 'ab' if z[l]['qual'] and max(z['L'],z[l]['len'])<=2500) or 'none' for z in rows))
 return out
if __name__=='__main__':
 sys.path.insert(0,str(E/'judge-self-loop-20261214/run/bin'))
 from lex import lexical
 assert pin(prev/'SHA256SUMS')=='4c7653ff0d6074d704af7f07355d3a441cadfa7495a0d2888c9ce7fac17469c9'
 assert pin(old/'SHA256SUMS')=='18e3bfeff6cbfe68d32f4d0ea245fa4453d6f7122d681b6e1e74efcd2c7e979f'
 aggregate={}
 for tag in ['ours','collab']:
  data,full=select(tag)
  agg=counts(data);aggregate[tag]=agg
  print(tag,agg['secondary'])
  store(R/'checks'/(tag+'.json'),data)
  if tag=='ours':
   xheld={z['idx'] for z in get(old/'rows.json') if z['risk']}
   badhash={sha(t[f]) for f in ('left','right','question') for seat,ids in get(old/'private/map.json').items() for t in get(old/'review'/seat/'packet.json') if int(ids[t['id']]['i']) in xheld}
   flags={};block=[];queued={}
   for k,t in full.items():
    txt={'q':t['q'],'g':t['g'],**{l:t[l] for l in data[k]['set']}}
    flags[k]={l:lexical(txt['q'],v) for l,v in txt.items() if l!='q'}
    if any(v['denied'] for v in flags[k].values()) or badhash&set(map(sha,txt.values())):block.append(k)
    else:queued[k]=txt
   print('queued',len(queued),'new pairs',sum(len(t)-2 for t in queued.values()),'denied',len(block))
   store(R/'private/texts.json',queued)
   store(R/'checks/screen.json',dict(flags=flags,denied=block,code=pin(Path(__file__)),prior_risk_hashes=sorted(badhash)))
 store(R/'coverage.json',aggregate)

