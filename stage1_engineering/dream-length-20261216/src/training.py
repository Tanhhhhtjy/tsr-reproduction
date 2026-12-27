"""Offline numeric replay of the frozen pair builder. No model execution."""
import json,sys,hashlib,statistics as st,collections,itertools
from pathlib import Path
from tokenizers import Tokenizer
root=Path(__file__).resolve().parents[1]
B=root.parent/'judge-stage1-20261119/rebuild'
D=root.parent/'dream-pair-shift-20261216'
base=B/'run'
def load(x):return json.loads(x.read_bytes())
def dump(name,v):(root/'checks'/name).write_text(json.dumps(v,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=1)+'\n')
def dig(b):return hashlib.sha256(b).hexdigest()
def pin(x,h):assert dig(x.read_bytes())==h,x.name
pin(B/'run-files-sha256.json','ed9897d87870665353022009ee84e545c7b39a437a09f8c8ef934d04ac5448aa')
pins=load(B/'run-files-sha256.json')
for path in ['data/iter1/1_'+t+'_judgement.json' for t in ['chosen','rejected']]+['data/iter1/D1/'+x+'.json' for x in ['complete','train','stats']]+['configs/Mf1.yaml','logs/Mf1.json']:
 pin(base/path,pins[path])
src=B/'src/frozen/src'
pin(src/'score_validation.py','914eaa458b88a09b22b3f074a5eb55b5fc37c04eb6bcfc06643e5ddd2f44fdb9')
pin(src/'length_pairing.py','9af69ded1f0a230f620250e4276acfa9370ac8ea9d04e2c4048e084202d2e3d8')
sys.path.insert(0,str(src))
from score_validation import remove_invalid_candidates
from length_pairing import select_first_distinct_pair
tokenfile=base/'models/M1/tokenizer.json'
pin(tokenfile,'6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b')
tok=Tokenizer.from_file(str(tokenfile))
def n(y):return len(tok.encode(y,add_special_tokens=False).ids)
def split(d):
 return ('long' if d>100 else 'short' if d< -100 else 'near')
def calc(pairs):
 return dict(chars=st.fmean(x-y for x,y in pairs),long=st.fmean(x>y for x,y in pairs),h=st.fmean(x for x,y in pairs),r=st.fmean(y for x,y in pairs),pairs=len(pairs))
def stages(c,r,h,l,actual):
 sets={k:[] for k in ['uncapped','capped','high','low','both']}
 for (a,sa),(b,sb) in itertools.product(zip(c['responses'],c['scores']),zip(r['responses'],r['scores'])):
  if a.strip()==b.strip():continue
  t=len(a),len(b)
  sets['uncapped'].append(t)
  if len(a)>2500:continue
  sets['capped'].append(t)
  if sa==h:sets['high'].append(t)
  if sb==l:sets['low'].append(t)
  if sa==h and sb==l:sets['both'].append(t)
 assert actual==sets['both'][0]
 return {k:calc(v)for k,v in {**sets,'first':[actual]}.items()}
def results(z):
 mean=lambda f:st.fmean(map(f,z))
 ag={k:{m:mean(lambda t:t['stages'][k][m])for m in ('chars','long','h','r')} for k in z[0]['stages']}
 inc={}
 for m in ['chars','long']:
  a,b,c,d,e,f=[ag[k][m] for k in ['uncapped','capped','high','low','both','first']]
  inc[m]=dict(pools=a,cap=b-a,high=((c-b)+(e-d))/2,low=((d-b)+(e-c))/2,first=f-e)
  assert abs(sum(inc[m].values())-f)<1e-8
 vals=[t['d'] for t in z]; tv=[t['ht']-t['rt'] for t in z]
 return dict(n=len(z),questions=len(set(t['qid']for t in z)),chars=dict(mean=st.fmean(vals),median=st.median(vals),pos=sum(v>0 for v in vals),neg=sum(v<0 for v in vals),zero=vals.count(0),bins=dict(collections.Counter(map(split,vals)))),tokens=dict(mean=st.fmean(tv),median=st.median(tv),pos=sum(v>0 for v in tv),neg=sum(v<0 for v in tv),zero=tv.count(0),max=max(max(t['ht'],t['rt']) for t in z)),over_R=sum(t['r']>2500 for t in z),stages=ag,contribution=inc)
def go():
 old={v['raw_index_zero_based']:v for v in load(D/'inputs/mapping.json').values()}
 C,R=[load(base/f'data/iter1/1_{role}_judgement.json') for role in ['chosen','rejected']]
 raw=(base/'data/iter1/D1/train.json').read_bytes().splitlines()
 stats=load(base/'data/iter1/D1/stats.json')
 assert len(C)==len(R)==5000
 z=[]; fail=collections.Counter();dropped=[0,0];seen={}
 for i,(x,y) in enumerate(zip(C,R)):
  assert x['prompt']==y['prompt']and len(x['responses'])==len(y['responses'])==7
  a,b=map(remove_invalid_candidates,(x,y))
  for k,v in enumerate((a,b)):dropped[k]+=7-len(v['scores'])
  v=select_first_distinct_pair(a,b,max_chosen_characters=2500)
  if not v['valid']:fail[v['reason']]+=1;continue
  j=len(z); tr=json.loads(raw[j]);H=v['chosen']['text'];Rj=v['rejected']['text'];s=v['rejected']['source']
  assert tr['prompt']==a['prompt'] and tr['chosen'][-1]['content']==H and tr['rejected'][-1]['content']==Rj
  if j in old:
   for k,txt in [('q',tr['prompt']),('H',H),('R',Rj)]:assert dig(txt.encode())==old[j][k]
  qid=seen.setdefault(tr['prompt'],len(seen))
  hi,lo=v['chosen_score'],v['rejected_score'];g=stages(a,a if s=='Mi' else b,hi,lo,(len(H),len(Rj)))
  assert v['valid_pair_combinations']==g['both']['pairs']
  z.append(dict(j=j,i=i,qid=qid,old=j in old,s=s,h=len(H),r=len(Rj),d=len(H)-len(Rj),ht=n(H),rt=n(Rj),hi=hi,lo=lo,gap=hi-lo,stages=g))
 assert len(z)==len(raw)==stats['n_pairs']==3965 and sum(t['old'] for t in z)==139
 assert sum(t['stages']['both']['pairs'] for t in z)==stats['valid_pair_combinations_total']
 assert sum(t['s']=='M0'for t in z)==stats['rejected_from_M0']
 assert sum(t['d']>0 for t in z)==2623
 groups=dict(all=z,old139=[t for t in z if t['old']],without139=[t for t in z if not t['old']],current=[t for t in z if t['s']=='Mi'],past=[t for t in z if t['s']=='M0'],gap1=[t for t in z if t['gap']==1],gap_gt1=[t for t in z if t['gap']>1],reject_legal=[t for t in z if t['r']<=2500],reject_over=[t for t in z if t['r']>2500],one_combination=[t for t in z if t['stages']['both']['pairs']==1])
 for side in ['Mi','M0']:
  for gap in sorted(set(t['gap'] for t in z)):
   part=[t for t in z if t['s']==side and t['gap']==gap]
   if part:groups[side+'_'+str(gap)]=part
 qa=collections.Counter(t['qid'] for t in z)
 groups['one_per_exact_prompt']=[t for t in z if qa[t['qid']]==1]
 ans=dict(retained=len(z),omitted=dict(fail),invalid=dropped,groups={k:results(v) for k,v in groups.items() if v})
 dump('pairs.json',z);dump('training.json',ans)
 for k in ['all','past','current','gap1','gap_gt1','without139','reject_legal']:
  t=ans['groups'][k]
  print(k,t['n'],t['chars']['pos'],round(t['chars']['mean'],2),{j:round(r,2) for j,r in t['contribution']['chars'].items()})
 print(ans['groups']['all']['tokens'])
if __name__=='__main__':go()
