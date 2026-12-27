"""Limit to factually screened full-score ties. No label enters online choice."""
from pathlib import Path
import sys,collections,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from transformers import AutoTokenizer
def bind():
 assert read(O/'checks/receipts.json')['n']==974 and read(O/'checks/independent.json')['verified']
 assert hfile(G/'SHA256SUMS')=='0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108' and read(G/'checks/independent.json')['ok']
 assert hfile(G/'rows.json')=='26c6f4414d27389fdfce55a64f34a61b42e6f2fec23318d52e1f8f56eae2efa2'
 rows=read(G/'rows.json')
 ids=sorted(set(rows)-set(read(O/'checks/withdrawn.json')),key=int)
 assert len(ids)==read(O/'summary.json')['n'] and len(rows)==140
 assert not set(ids)&set(read(G/'checks/withdrawn.json')) and set(ids)<=set(read(J/'checks/safe.json')['allow'])
 risk=set(read(J/'private/deny.json'));old=read(J/'private/initial.json')
 snapshots=read(J/'checks/origins.json')
 files=[]
 def train(name):
  p=B/'run/data'/name/'train.json';c=read(p.parent/'complete.json');files.extend([p,p.parent/'complete.json'])
  assert hfile(p)==c['sha256']
  d=[json.loads(l) for l in p.open()]
  assert len(d)==c['rows']
  return d
 early=train('iter0/D2');late=train('iter1/D1')
 oldQ=[(norm(z['prompt']),gs(z['prompt'])) for z in early]
 lateby=collections.defaultdict(list)
 for z in late:lateby[z['prompt']].append(z)
 raw={}
 for a,k in [('H','chosen'),('B','future')]:
  p=B/'run/data/iter1'/('1_'+k+'_judgement.json');files.append(p)
  assert hfile(p)==snapshots[str(p.relative_to(P))]
  data=read(p);raw[a]={i:data[int(i)] for i in ids};del data
 sysdir=E/'judge-self-loop-20261214/run/bin';sys.path.insert(0,str(sysdir))
 from lex import lexical
 files.append(sysdir/'lex.py')
 t=AutoTokenizer.from_pretrained(M/'M0',trust_remote_code=False,local_files_only=True)
 jobs={};mapping={};screened={};nslot=0;over=collections.Counter();nwords=0;mac=0
 for i in ids:
  v=rows[i];use=old[i];q=use['q'];ph=digest(q)
  assert ph not in risk and ph==digest(raw['H'][i]['prompt'])==digest(raw['B'][i]['prompt'])
  d=[z for z in lateby[q] if z['chosen'][-1]['content']==use['H']]
  assert len(d)==1
  messages=d[0]['chosen'][:-1];assert [z['role'] for z in messages]==['system','user'] and messages[-1]['content']==q
  prompt=t.apply_chat_template(messages,tokenize=False,add_generation_prompt=False)
  pre=t.encode(prompt,add_special_tokens=False)
  assert t.bos_token_id==128000 and t.eos_token_id==128001 and pre[-512:][0]!=128000
  prefix=[t.bos_token_id]+pre[-512:]
  normq=norm(q);w=gs(q)
  overlaps=[j for j,(name,x) in enumerate(oldQ) if name==normq or (w and x and 5*len(w&x)>=4*len(w|x))]
  case=[];by={};cut=False
  for a in 'BH':
   for z in v[a]:
    if z['reason']!='eligible' or z['score']!=5:continue
    nslot+=1
    ans=raw[a][i]['responses'][z['slot']];ch=digest(ans)
    assert ans.strip() and ch==z['answer'] and ch not in risk and len(ans)==z['L']<=2500
    assert 'X' not in z['votes'] and not any(c in ans for c in ('<|','|>','<<<','>>>','\0'))
    screened[i+'/'+ch]=r=lexical(q,ans);assert not r['denied'] and not r['historical']
    if ch not in by:
     text=t.apply_chat_template([{'role':'assistant','content':ans}],tokenize=False,add_generation_prompt=False)
     y=t.encode(text,add_special_tokens=False)+[t.eos_token_id]
     assert y[-3:]==[128001,198,128001]
     seq=(prefix+y)[:2048];c=len(seq)-len(prefix);assert c>4
     cut |= len(pre)>512 or c!=len(y)
     nwords+=c
     by[ch]=dict(suffix=y[:c],answer=ch,L=len(ans),untrimmed=len(y))
    case.append(dict(a=a,slot=z['slot'],answer=ch,seen_positive=any(x['chosen'][-1]['content']==ans for x in lateby[q]),seen_negative=any(x['rejected'][-1]['content']==ans for x in lateby[q])))
  assert case[0]['answer']==digest(use['B']) and next(y for y in case if y['a']=='H')['answer']==digest(use['H'])
  # Each prefix in a topic uses the same batch shape; masked tail tokens never scored.
  cap=max(len(prefix)+len(v0['suffix']) for v0 in by.values())
  mac+=cap*len(by)
  jobs[i]=dict(prefix=prefix,candidates=list(by.values()),cap=cap)
  mapping[i]=dict(prompt=ph,early_match=overlaps,count_late=len(lateby[q]),selectedH=digest(use['H']),selectedB=digest(use['B']),pre_tokens=len(pre),cut=bool(cut),slots=case)
  over.update(dict(primary=int(not overlaps),overlap=int(bool(overlaps)),trim=int(cut),prompt_trim=int(len(pre)>512),late_dup=int(len(lateby[q])>1),n=len(case),unique=len(by),seen_pos=sum(z['seen_positive'] for z in case),seen_neg=sum(z['seen_negative'] for z in case)))
 write(R/'inputs/layouts.json',jobs)
 write(R/'inputs/mapping.json',mapping)
 write(R/'checks/screen.json',screened)
 doc=dict(questions=len(ids),answers=len(screened),counts=over,scored=nwords,physical=mac,maximum=max(z['cap'] for z in jobs.values()),slots=nslot,inputs={str(p.relative_to(P)):hfile(p)for p in files})
 write(R/'checks/stats.json',doc)
 print('bound',len(ids),len(screened),over,nwords,mac,doc['maximum'])
if __name__=='__main__':bind()
