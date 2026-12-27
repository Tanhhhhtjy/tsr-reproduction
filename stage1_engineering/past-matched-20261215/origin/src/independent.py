"""Rejoin archived answers from bare identifiers and text only. Never read private map."""
import sys,ast,json,hashlib,os,collections
from pathlib import Path
S=Path(__file__).resolve().parents[1];R=S.parent;D=R.parents[1]/'tsr-collab-qst137-20261108/ours/x/pipeline_data/iter1'
os.umask(0o077)
def read(p):return json.loads(p.read_bytes())
def h(t):return hashlib.sha256(t.encode() if isinstance(t,str) else t).hexdigest()
def write(p,z):
 if p.exists():assert read(p)==z
 else:p.write_text(json.dumps(z,ensure_ascii=False,sort_keys=True,indent=1)+'\n')
before={v['idx']:v['verdict'] for v in read(R/'standalone/rows.json') if v['group']=='fixed' and v['arm']=='g' and v['verdict'] in ['no','yes'] and not v['risk']}
spec=read(S/'protocol.json');nxt=read(R/'census/rows.json')
src={};flags={};ss={};original={};ix={};prompts={}
for j,l in enumerate((D/'D2/train.json').read_text().splitlines()):
 i=str(j)
 if i not in before:continue
 a=json.loads(l);c=a['chosen'];c=ast.literal_eval(c) if isinstance(c,str) else c
 g=[x['content'] for x in c if x['role']=='assistant'][-1];q=a['prompt']
 assert h(g)==read(R/'census/checks/inventory.json')[i]['chosen']
 prompts[i]=h(q);ix[i,h(g.strip())]='g';original[i]=h(g.strip())
for kind in ['chosen','future']:
 p=D/f'1_{kind}_judgement.json';assert h(p.read_bytes())==spec['inputs'][kind];tab=read(p)
 for i in before:
  entry=tab[int(i)];assert h(entry['prompt'])==prompts[i]
  assert len(entry['responses'])==7
  for j,t in enumerate(entry['responses']):
   token=h(t.strip());w=(i,token)
   if len(entry['scores'])==7:ss.setdefault(w,set()).add(entry['scores'][j])
   if before[i]!='no' or not t.strip() or len(t)>2500 or token==original[i]:continue
   ix[w]=h(i+'::'+t.strip());src.setdefault(w,set()).add(kind)
assert len(src)==205 and len(ix)==238 and len(set(prompts.values()))==33
rev={v:k for k,v in prompts.items()};seen={}
for grp in spec['panels']:
 group={}
 for seat in grp:
  base=S/'review'/seat;votes=read(base/'votes.json')
  assert h((base/'votes.json').read_bytes())==read(base/'receipt.json')['votes']
  for ans in read(base/'packet.json'):
   assert set(ans)=={'prompt','answer','id'}
   w=(rev[h(ans['prompt'])],h(ans['answer'].strip()))
   assert w in ix and w not in group
   assert h(ans['answer'])==read(S/'checks/index.json')[w[0]][ix[w]]['text']
   group[w]=votes[ans['id']][0]
 assert group.keys()==ix.keys()
 for w,v in group.items():seen[w]=seen.get(w,'')+v
rows=read(S/'rows.json');res=read(S/'results.json')
assert all(rows[w[0]]['marks'][ix[w]]==v for w,v in seen.items())
blocked={w[0] for w,v in seen.items() if 'X' in v}
topics={i for i,v in before.items() if i not in blocked and v=='no'}
hits={w for w in src if seen[w]=='YY' and w[0] in topics}
ok={w[0] for w in hits};strict={i for i in ok if seen[i,original[i]]=='NN'}
assert res['withdrawn']==sorted(blocked) and len(strict)==res['primary'] and len(ok)==res['secondary']
assert len(hits)==res['votes_alternatives'].get('YY',0)
a={i for i,t in hits if 'chosen' in src[i,t]};b={i for i,t in hits if 'future' in src[i,t]}
assert res['sources']=={k:len(z) for k,z in [('chosen',a-b),('future',b-a),('chosen+future',a&b),('none',topics-ok)] if z}
def score(w):
 vals=ss.get(w,set())
 if len(vals)==1:
  x=next(iter(vals))
  if type(x) in [int,float] and 0<=x<=5:return x
 return None
p={}
for i in sorted(topics):
 w0=(i,original[i]);g=score(w0);sub={w for w in hits if w[0]==i};alln=sum(w[0]==i for w in src)
 rel=collections.Counter();label=collections.Counter()
 for w in sub:
  f=score(w)
  rel['unknown' if None in [g,f] else 'greater' if f>g else 'equal' if g==f else 'lower']+=1
  val=nxt[i]['items'].get(ix[w])
  label[val['label'] if val else 'not_compared']+=1
 assert (len(sub),alln)==(rows[i]['alternatives_YY'],rows[i]['available'])
 p[i]=dict(orig=seen[w0],answers=alln,yy=len(sub),random_share=len(sub)/max(1,alln),self_score=rel,archived_comparison=label)
assert res['single']==sum(t['yy']==1 for t in p.values()) and res['multiple']==sum(t['yy']>=2 for t in p.values())
yy=[t for t in p.values() if t['yy']]
y=sum(t['random_share'] for t in p.values())
extra=dict(pre_note=h((S/'checks/secondary.md').read_bytes()),eligible=len(topics),YY=len(hits),random_expectation_topics=y,mean_per_original_18=y/18,any_strictly_higher=sum('greater' in t['self_score'] for t in yy),any_tied=sum('equal' in t['self_score'] for t in yy),any_directly_compared=sum(set(t['archived_comparison'])!={'not_compared'} for t in yy),any_reverse_win=sum(any(x.startswith('other') for x in t['archived_comparison']) for t in yy),detail=p)
write(S/'checks/secondary.json',extra)
out=dict(rebuilt=True,ballots=len(seen)*2,original=len(before),benefit=len(ok),replicated=len(strict),chosen_topics=len(a),future_topics=len(b),both=len(a&b),risk=sorted(blocked),original_ids=sorted(topics),retested_ids=sorted(strict),result=h((S/'results.json').read_bytes()),script=h(Path(__file__).read_bytes()))
write(S/'checks/recomputed.json',out)
print('recomputed',len(seen),len(strict),len(ok),{k:v for k,v in extra.items() if k!='detail'})
