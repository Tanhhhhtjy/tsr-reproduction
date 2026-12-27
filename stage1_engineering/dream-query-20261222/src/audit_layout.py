"""Independently reconstruct each token layout without the binding helpers or chat template execution."""
import sys,os,json,hashlib,re,ast,collections
from pathlib import Path
from tokenizers import Tokenizer
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
def sha(b):return hashlib.sha256(b.encode() if isinstance(b,str) else b).hexdigest()
def pack(a):return json.dumps(a,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def read(k):return json.loads((R/k).read_bytes())
def store(k,z):
 p=R/k;raw=(json.dumps(z,sort_keys=True,indent=2)+'\n').encode()
 if not p.exists():
  with p.open('xb') as f:f.write(raw)
 assert p.read_bytes()==raw
def run():
 x=read('checks/binding.json')
 def archive(p):
  b=(P/p).read_bytes();assert x['sources'][p]==sha(b)
  return json.loads(b)
 def src(name,p):return archive('engineering/dream-'+name+'-20261216/'+p)
 def new(p):return src('fresh',p)
 reader=read('checks/assets.json')
 tok=(P/reader['model']/'tokenizer.json').read_bytes()
 assert sha(tok)==reader['sha']['tokenizer.json']
 t=Tokenizer.from_str(tok.decode())
 tokid=lambda q:t.encode(q,add_special_tokens=False).ids
 msg=(P/'engineering/judge-stage1-20261119/rebuild/src/frozen/src/build_pairs.py')
 assert sha(msg.read_bytes())==x['sources'][str(msg.relative_to(P))]
 sysmsg=ast.literal_eval(next(l[6:] for l in msg.read_text().splitlines() if l.startswith('SYS = ')))['content']
 header=tokid('<|assistant|>\n')
 seq=read('inputs/sequences.json');flip=read('inputs/flips.json');trace=read('private/map.json')
 assert len(header)==5
 cases=src('reference-stress','inputs/questions.json')
 truths=collections.Counter();seen=set()
 def check(job,content,positions,body):
  v=seq[job['uid']]
  assert content+body[:-1]==v['ids']
  assert v['n0']==len(content) and v['targets'][job['index']]==body
  assert v['pos']==positions
  assert sha(pack([v['ids'],v['pos'],v['n0']]))==job['uid']
  seen.add(job['uid'])
 def format_pair(q,a):
  left='<|system|>\n'+sysmsg+'<|end_of_text|>\n<|user|>\n'
  pre=[128000]+tokid(left+q+'<|end_of_text|>\n')[-512:]
  suf=tokid('<|assistant|>\n'+a+'<|end_of_text|>\n')+[128001]
  assert pre[-2:]==[128001,198] and suf[:5]==header and suf[-3:]==[128001,198,128001]
  return pre,suf
 mechanical=collections.Counter()
 for k,d in cases.items():
  f=k.split('-')[0]
  for tag in 'AB':
   q=d['questions'][tag]
   field=q.splitlines()
   if f=='update':
    vals=set(re.findall(r'current code (\w)\.',q))
   elif f=='qualify':
    lim=int(re.search(r'least (\d+)',q).group(1))
    vals={entry for entry,n in re.findall(r'Entry ([A-Z]) has (\d+)',q) if int(n)>=lim}
   else:
    nums=list(map(int,re.findall(r'\d+',q)));assert len(nums)==4
    vals={str(a+b if f=='add' else a-b) for a,b in zip(nums[::2],nums[1::2])}
   assert len(vals)==2 and {label for label in 'AB' if d[label] in vals}=={tag}
   occurring=tuple(bool(re.search(r'(?<![A-Za-z0-9])'+d[h]+r'(?![A-Za-z0-9])',q)) for h in 'AB')
   mechanical['%s_%s'%(f,sum(occurring))]+=1
   truths[f]+=1
   for h in 'AB':
    pre,suf=format_pair(q,d[h])
    body=suf[len(header):-3]
    assert len(body)==1
    pos=list(range(len(pre)+len(header)))
    keep=[a for a in pos if not len(pre)-2-len(tokid(q))<=a<len(pre)-2]
    check(flip[k][tag][h]['full'],pre+header,pos,body)
    check(flip[k][tag][h]['blind'],[(pre+header)[a]for a in keep],keep,body)
 # Only public questions and answers with the original screening and no later withdrawals.
 dropped=set(new('checks/ballots.json')['all_risk'])
 order=new('run/order.json');votes=new('run/votes.json')
 answers={u['id']:u for u in new('inputs/judge.json') if u['root'] not in dropped}
 current=src('history-read','inputs/layouts.json')
 original=src('history-read','inputs/mapping.json')
 first=src('disagreement','private/initial.json')
 add=src('supply','private/new.json')
 letters=src('supply','rows.json')
 regions=collections.Counter()
 confirmation=read('private/bridge.json')
 for r in read('private/rows.json'):
  idx=r['i']
  if r['case']=='cross':
   assert idx not in dropped
   assert [v['token'] if v else None for v in r['items']]==[order[idx][tag]['first'] for tag in 'hb']
  else:
   assert not original[idx]['early_match']
   assert [v['token'] for v in r['items']]==list(dict.fromkeys(k['answer'] for k in letters[idx]['H'] if k['reason']=='eligible' and k['score']==5))
  for a in r['items']:
   if not a:continue
   k=a['token']
   if r['case']=='cross':
    q=answers[k]['q'];ans=answers[k]['answer'];y=''.join(votes[k]);assert answers[k]['root']==idx
   else:
    link=next(t for t in letters[idx]['H'] if t.get('answer')==k and t['reason']=='eligible')
    q=first[idx]['q'];ans=first[idx][link['prior_key']] if link['prior_key'] else add[idx][k]['answer']
    y=link['votes']
   assert sha(q)==r['q'] and sha(ans)==a['answer'] and len(ans)==a['L']
   assert a['grade']=={'YY':'Y','NN':'N'}.get(y,'U')
   regions[r['case']+'_statuses']+=1
   if not r['scored']:continue
   z=trace[a['ref']];assert z['i']==idx and z['k']==k
   pre,suf=format_pair(q,ans)
   body=suf[len(header):-3];assert sha(pack(body))==z['body']
   assert z['layout']==sha(pack([pre,suf]))
   q_end=len(pre)-2;first_q=max(1,q_end-len(tokid(q)))
   assert [first_q,q_end]==z['qspan'] and sha(pack(pre[first_q:q_end]))==z['query_ids']
   all_pos=list(range(len(pre)+len(suf)-4))
   keep=[v for v in all_pos if v<first_q or v>=q_end]
   check(z['blind'],[(pre+header)[v]for v in keep if v<len(pre)+5],keep,body)
   if 'uid' in z['full']:check(z['full'],pre+header,all_pos,body)
   else:
    row=current[idx]
    assert pre==row['prefix']
    p=next(j for j,l in enumerate(row['candidates']) if l['answer']==k)
    assert row['candidates'][p]['suffix']==suf
    assert z['full']['start']==len(header)+sum(len(l['suffix']) for l in row['candidates'][:p])
    if a['ref']==confirmation['row']:check(confirmation['ref'],pre+header,all_pos,body)
   regions[r['case']+'_layout']+=1
 assert seen==set(seq)
 val=dict(verified=True,layouts=len(seen),targets=dict(regions),checked_control_worlds=dict(truths),answers_in_question=dict(mechanical),
   no_label_features=True,records_digest=sha((R/'private/map.json').read_bytes()))
 store('checks/layout-audit.json',val)
 print(pack(val))
if __name__=='__main__':run()
