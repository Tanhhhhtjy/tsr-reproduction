"""Alternate TARGET minus log-normalizer track. Work with the original integer patterns."""
import json,hashlib,os,sys,math,itertools,statistics
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from tokenizers import Tokenizer
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
d=Path(__file__).resolve().parents[1];parent=d.parent;project=parent.parent
def sig(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def val(p):return json.loads(p.read_bytes())
r=d/'checks/rows.json';s=d/'summary.json';x=val(r);u=val(s)
assert sig(s)=='fb9e7577e89e20ae79de5d7a54e13fb7f71d48318db0e18bc01674d820678e2a'
assert sig(r)==u['rows']and sig(d/'src/count.py')==u['script']==x['program']
for p,h in x['inputs'].items():assert sig(project/p)==h
p=parent/'dream-pair-shift-20261216'
layout=val(p/'inputs/layouts.json')
assert set(layout)==set(x['keys'])and len(layout)==139
votes=val(parent/'dream-choice-20261227/checks/rows.json')
ties=val(parent/'dream-roles-20261222/checks/linked.json')
assert set(ties)==set(layout)
tkp=parent/'judge-stage1-20261119/rebuild/run/models/Mf1/tokenizer.json'
assert sig(tkp)=='6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b'
tk=Tokenizer.from_file(str(tkp))
vs=[];bank=defaultdict(set)
for k in range(128256):
 w=tk.decode([k],skip_special_tokens=False)
 vs.append(w)
 if '\ufffd'not in w:bank[w.lower()].add(k)
def typ(i):
 w=vs[i]
 if '\ufffd'in w:return 'broken'
 if not w or w.isspace():return 'space'
 if any(i.isdigit()for i in w):return 'number'
 if not any(i.isalpha()for i in w):return 'symbol'
 if any(i.isupper()for i in w):return 'cap'
 return 'letter'
def lse(x):
 top=float(max(x));return top+math.log(math.fsum(np.exp(x-top)))
err=Counter();wrong=Counter();npos=Counter();views=0
derived={}
for key,row in x['keys'].items():
 rr=ties[key]
 raw=rr['votes']['H>R']
 sign=1 if min([v or 0 for v in raw])>0 else -1 if max([v or 0 for v in raw])<0 else 0
 assert sign==row['sign']and ('M0'if rr['origin']=='M0'else'M1')==row['origin']
 arms=layout[key]['candidates'];seq=[elem['suffix']for elem in arms]
 assert [elem['answer']for elem in arms]==[rr['ids'][name] for name in 'HR']
 lines={};centers=defaultdict(list)
 for model in ('Mf1','M1'):
  path=p/'raw'/model/(key+'.npz')
  assert str(path.relative_to(project))in x['inputs']
  with np.load(path,allow_pickle=False) as raw:
   trace=raw['log'].astype(float)
   # reconstruct the high two bytes of a little-endian FP32 value
   assert sys.byteorder=='little' and raw['witness'].dtype==np.uint16
   full=np.zeros((2,128256),dtype=np.float32)
   full.view(np.uint16)[:,1::2]=raw['witness']
   fn=full.astype(float)
  original=trace[:,2]
  alt=trace[:,0]-trace[:,1]
  lines[model]=(original,alt)
  err['normalizer']=max(err['normalizer'],float(max(abs(original-alt))))
  for i,z in enumerate(seq):
   term=z[len(z)//2];coord=len(z)//2+(len(seq[0])if i else 0)
   assert fn[i,term]==trace[coord,0]and trace[coord,3]==fn[i].max()
   uids=sorted(bank[vs[term].lower()])or[term]
   err['witness']=max(err['witness'],abs(fn[i,term]-lse(fn[i])-original[coord]))
   val0=fn[i,term]-lse(fn[i]);w1=lse(fn[i,uids])-lse(fn[i]);w2=val0-w1
   assert len(uids)-1==row['mid']['HR'[i]]['alternatives']
   centers[i].append([val0,w1,w2])
 for j in (0,1):
  v=row['mid']['HR'[j]]
  for col,(a,b)in zip(['term','lower','within'],zip(*centers[j])):
   err['word']=max(err['word'],abs(a-b-v[col]))
  views+=1
 checkvals={}
 for mode in (0,1):
  a=lines['Mf1'][mode]-lines['M1'][mode]
  cut=len(seq[0]);arr=[a[:cut],-a[cut:]];names=defaultdict(list)
  for j,(z,v)in enumerate(zip(seq,arr)):
   side='HR'[j]
   other=set(seq[1-j][5:-3])
   parts=defaultdict(list)
   for loc,(token,y)in enumerate(zip(z,v)):
    names['full'].append(y)
    if loc<len(z)-2:names['live'].append(y)
    if 5<=loc<len(z)-3:
     label=typ(token)
     names['body'].append(y)
     names['both'if token in other else'unique'].append(y)
     if label in ('letter','number'):names['retain'].append(y)
     if label=='letter':names['letters'].append(y)
    else:label='header' if loc<5 else ('stop','nl','end')[loc-len(z)+3]
    parts[label].append(y if not j else -y)
    if not mode:npos[label]+=1
   if not mode:
    for k,obj in row['detail'][side].items():
     assert obj['n']==len(parts[k]) and abs(math.fsum(parts[k])-obj['delta'])<1e-10 and abs(math.fsum(map(abs,parts[k]))-obj['mag'])<1e-10
  for m in (1,5):
   idx=np.argsort(-np.abs(names['body']),kind='stable')
   ids=set(idx[:m])
   names['minus'+str(m)]=[t for i,t in enumerate(names['body'])if i not in ids]
   if not mode:assert abs(math.fsum(abs(names['body'][i])for i in ids)-row['mag']['max'+str(m)])<1e-10
  for k,expected in row['compare'].items():
   result=math.fsum(names[k])
   if not mode:
    assert abs(result-expected)<1e-9
    checkvals[k]=result
   else:
    err[k]=max(err[k],abs(result-expected))
    if np.sign(expected)!=np.sign(result):wrong[k]+=1
 derived[key]=checkvals
for layer,obj in u['by'].items():
 aa=[v for k,v in x['keys'].items()if layer in ('all',('past'if v['origin']=='M0'else 'current'),{1:'orig_h',-1:'orig_r',0:'unknown'}[v['sign']])or layer=='matched' and v['scope']=='primary']
 assert obj['n']==len(aa)
 for key,a in obj['accounting'].items():
  col=[v['compare'][key]for v in aa]
  assert a['positive']==sum(y>0 for y in col)and a['zero']==col.count(0)
  assert a['agree']==sum(v['sign']*y>0 for v,y in zip(aa,col)) and a['disagree']==sum(v['sign']*y<0 for v,y in zip(aa,col))
  assert abs(a['mean']-statistics.mean(col))<1e-10 and a['median']==statistics.median(col)
 for name,b in obj['breakdown'].items():
  for k in 'HR':
   for stat in ('n','delta','mag'):
    assert abs(math.fsum(v['detail'][k][name][stat]for v in aa)-b[k][stat])<1e-8
  assert abs((b['H']['delta']-b['R']['delta'])/len(aa)-b['contributes'])<1e-10
 for code,st in obj['middle'].items():
  arm,filt=code.split('_',1)
  entries=[(a,v['mid'][a]) for v in aa for a in 'HR' if arm in (a,'all')]
  q=[(a,x)for a,x in entries if filt=='all' or filt=='body'and x['region']not in ('header','end','nl','stop')or filt=='has_alt' and x['alternatives']>0]
  assert st['n']==len(q) and st['opposite']==sum(y['lower']*y['term']<0 for _,y in q)
  for band,r2 in st['by'].items():
   assert abs(sum(v[band]for a,v in q if a=='H')-sum(v[band]for a,v in q if a=='R')-r2['net'])<1e-8
   assert abs(sum(abs(v[band])for a,v in q)-r2['abs'])<1e-8
assert err['witness']<5e-5 and err['word']<1e-10
result=dict(pass_exact=True,code=sig(Path(__file__)),file=sig(s),q=len(derived),positions=npos,middle=views,full_distributions=2*views,check_columns=err,sensitivity_flips=wrong)
o=d/'checks/independent.json'
if o.exists():assert val(o)==result
else:o.write_text(json.dumps(result,indent=1,sort_keys=True)+'\n')
print(result)
