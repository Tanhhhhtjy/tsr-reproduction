"""Independent bounds from the archived blind pair signs, answer hashes and original five logits."""
from pathlib import Path
import hashlib,sys,json,os
from decimal import Decimal as D,getcontext
getcontext().prec=70
assert sys.flags.isolated and not os.environ.get("CUDA_VISIBLE_DEVICES")
R=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def data(p):return json.loads(p.read_bytes())
def original(k,name):
 base=R.parent/f"dream-{k}-20261216"
 pins={str(Path(line[66:])):line[:64] for line in (base/'SHA256SUMS').read_text().splitlines()}
 assert digest(base/name)==pins[name]
 return data(base/name)
def rd(k):return data(R/'checks'/f'{k}.json')
def vote(v):return 'Y' if v=='YY' else 'N' if v=='NN' else 'U'
def sign(v):return 'unknown' if None in v else 'over' if all(x>0 for x in v) else 'under' if all(x<0 for x in v) else 'tie' if not any(v) else 'split'
tags=original('opportunity','private/links.json')
duels=original('opportunity','rows.json')
sources=original('supply','rows.json')
i0=set(i for i,x in original('history-read','inputs/mapping.json').items() if not x['early_match'] and 'R' in tags[i]['tags'])
by_id={x['id']:x['digit_logits'] for x in data(R/'raw/read.json')['rows']}
weight={}
for t in data(R/'private/ties.json'):
 if t['root'] in i0:
  w=[D(x).exp() for x in by_id[t['id']]]
  weight[t['root'],t['key']]=sum(k*a for k,a in enumerate(w,1))/sum(w)
rows={x['i']:x for x in rd('match-rows')}
assert len(rows)==len(i0)==137 and set(rows)==i0
calc=rd('match')
assert digest(R/'checks/match-rows.json')==calc['rows']
same=measured=0
labels={}
for i in sorted(i0):
 l=tags[i]['tags'];u=sources[i]['H'];d=duels[i]['directions'];row=rows[i]
 answer={}
 for v in sorted(u,key=lambda a:a['slot']):
  if v['reason']=='eligible' and v['score']==5:answer.setdefault(v['normalized'],v)
 a=list(answer.values());keys=[x['answer'] for x in a]
 assert l['H']==row['orig']==keys[0] and l['R'] not in keys
 assert len(set(keys))==len(a)
 all5=all(x['score']==5 for x in u)
 m={x['answer']:vote(x['votes']) for x in a}
 if len(set(m.values()))>1:
  options=[max(keys,key=lambda v:weight[i,v])];measured+=1
 else:
  assert all((i,v) not in weight for v in keys)
  options=keys
 assert row['possible']==options and all5==row['all5']
 assert row['R']==vote(tags[i]['vv']['R'])
 assert m[keys[0]]==row['H'] and all(m[k]==row['J'] for k in options)
 record={}
 for tag in ('H','A','B'):
  if tag not in l or l[tag] not in keys:continue
  v=d[tag+'R'];s=sign(v)
  if l[tag] in record:
   assert tag=='A' and l[tag]==l['H'] and v==d['HR'];same+=1
  record[l[tag]]=s
 assert row['J_vs_R']==[record.get(v,'uncompared') for v in options]
 assert row['H_vs_R']==sign(d['HR'])
 labels[i]=(all5,m[l['H']],m[options[0]],row['R'],sign(d['HR']),set(record.get(v,'?') for v in options))
assert same==6
for name,flag in [('all',None),('rest',False),('all5',True)]:
 for typ in ['strict','positive_only']:
  current=0;possible={0}
  for i,(g,start,end,r,old,out) in labels.items():
   if flag is not None and flag!=g:continue
   if typ=='strict' and r!='N':continue
   current+=int(start=='Y' and old=='over')
   steps={int(end=='Y' and v=='over') for v in out}
   if '?' in out and end=='Y':steps.add(1)
   possible={t+k for k in steps for t in possible}
  ref=calc['results'][name][typ]['total']
  assert current==ref['known_H_win']
  assert possible==set(range(ref['J_min_win'],ref['J_max_win']+1))
  assert [min(possible)-current,max(possible)-current]==ref['net']
summary=dict(checked=True,rows=len(i0),measured=measured,reused_H_equals_A=same,intervals=6,program=digest(Path(__file__)),result=digest(R/'checks/match.json'))
p=R/'checks/match-independent.json'
if p.exists():assert data(p)==summary
else:p.write_text(json.dumps(summary,sort_keys=True,indent=1)+'\n')
print(summary)
