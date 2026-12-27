import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""Independent replay. No generated texts outside the sealed input files, no model inference."""
import re,itertools,ast,decimal
from fractions import Fraction
from collections import Counter
from itertools import product
def literal(z,field):
 word=z.strip(' \t.,!()[]{}:;').casefold()
 if field=='Color':return word if word.isascii() and word.isalpha() else None
 if not word or len(word)>20:return None
 if ',' in word and re.fullmatch(r'[+-]?\d{1,3}(?:,\d{3})+(?:\.0+)?',word) is None:return None
 word=word.replace(',','')
 if re.fullmatch(r'[+-]?[0-9]+(?:\.0+)?',word):return str(int(decimal.Decimal(word)))
def values(answer,fields):
 fail={k:None for k in fields}
 if answer['finish']!='stop':return fail
 z=answer['text']
 if any(t in z for t in ('<|','|>','\0')):return fail
 text=''.join(c for c in z if ord(c)not in (42,95,96,35))
 seq=[]
 for line in text.splitlines():
  for entry in line.split(';'):
   for w in re.split(r'(?i),\s*(?=count\b|color\b)',entry):
    if w.strip():seq.append(w.strip())
 if len(seq)<len(fields):return fail
 result={}
 for k,v in zip(fields,seq[-len(fields):]):
  s=re.sub(r'^(?:\d+\)|\d+\.|[-•])\s+','',v,1)
  s=re.sub(r'(?i)^(?:final\s+)?(?:answers?|results?)\s*[:=]\s*','',s,1)
  fixed=re.split(r'(?i)^\s*(count|color)\s*(?:=|:|is\b)\s*(?=.)',s)
  if len(fixed)==3:_,field,s=fixed;field=field.title()
  else:field=k
  if field not in fields or field in result:return fail
  result[field]=literal(s,field)
 return result
def simple_truth(lines):
 numbers=list(map(int,re.findall('[0-9]+',lines['Count'])))
 assert len(numbers)==2
 # Independent arithmetic reconstruction via balance.
 target=next(n for n in range(100,1000)if (n+numbers[1]==numbers[0] if 'sold' in lines['Count']else n-numbers[1]==numbers[0]))
 color=lines['Color']
 data,question=color.split('. What color ')
 if 'chart,' in data:
  nm=question.split()[1]
  hue=next(unit.split()[-1] for unit in data.split(', ')[1:] if unit.split()[0]==nm)
 else:
  score=int(re.findall('[0-9]+',question)[0])
  groups=data.split(': ')[-1].split(', ')
  hue=next(v.split()[-1]for v in groups if int(v.split()[0])<=score<=int(v.split()[2]))
 return {'Count':str(target),'Color':hue}
def audit():
 env();protocol()
 summary=read('results.json');raw=read('raw/outputs.json')
 seal=read('checks/output-seal.json');pseal=read('checks/pick-seal.json')
 jobs=read('inputs/jobs.json')
 assert seal['outputs']==pseal['outputs']==sha(R/'raw/outputs.json') and seal['protocol']==raw['protocol']==summary['versions']['protocol']==sha(R/'protocol.json')
 assert pseal['picks']==sha(R/'checks/picks.json')and pseal['time']>=seal['utc']>=raw['end']
 tok=loadtok()
 z={row['uid']:row for row in raw['rows']}
 if raw.get('receipts'):
  merged=[]
  for path,d in raw['receipts'].items():
   assert sha(R/path)==d
   x=read(path);assert x['witness']['diff']<=.005 and x['witness']['argmax_equal']
   merged.extend(x['rows'])
  assert merged==raw['rows']
 safe=read('inputs/template.json')
 assert set(z)==set(jobs) and len(z)==256
 for uid,d in z.items():
  assert digest(canon(jobs[uid]['ids']))==uid and digest(d['text'])==d['hash']
  nums=d['gen']
  assert nums and len(nums)<=d['cap']==jobs[uid]['cap']and 128001 not in nums[:-1]
  stop=nums[-1]==128001
  assert (stop and d['finish']=='stop')or(not stop and len(nums)==d['cap']and d['finish']=='length')
  encoded=tok.backend_tokenizer.decode(nums[:-1]if stop else nums,skip_special_tokens=False)
  assert encoded==d['text']
 answers=read('checks/by-state.json');grouped=read('checks/by-source.json')
 ref={x['view']:x for x in answers}
 rows={x['group']:x for x in grouped}
 assert len(ref)==128 and len(rows)==32
 # Rebuild from the anonymous jobs. Derive task algebra from text and link by the actual subquestion lines.
 direct={};alone={};ids={}
 for k,v in jobs.items():
  text=tok.backend_tokenizer.decode(v['ids'][1:],skip_special_tokens=False)
  assert v['ids'][0]==128000 and text.startswith('<|system|>\n'+safe['system']+'<|end_of_text|>\n<|user|>\n')
  cut=text.split('<|user|>\n')[1].split('<|end_of_text|>')[0].split('\n\n')[-1]
  order=[c.split(':')[0]for c in cut.split('\n')]
  assert set(order)<={'Count','Color'} and v['cap']==len(order)*64
  r=values(z[k],order)
  if len(order)==1:alone[cut]=r
  else:direct[k]=(dict(zip(order,cut.splitlines())),r)
 assert len(alone)==len(direct)==128
 selected={x['combined']:x for x in read('checks/picks.json')}
 assert set(ref)==set(selected)==set(direct)
 allcases=[];tot=Counter();rootdetail=[];bootstrap={}
 for src in read('inputs/routes.json'):
  a=src['source'];keys=[w['combined']for w in src['worlds']]
  r=rows[a]
  hit={'joint':set(),'split':set()};weights=Counter()
  facts={}
  for k in keys:
   lines,joined=direct[k];fac=tuple(lines[mode]for mode in ('Count','Color'))
   x,y=fac;truth=simple_truth(lines)
   split={**alone[x],**alone[y]}
   truth_slot=src['candidates'].index(truth)
   assert ref[k]['label']==truth_slot and ref[k]['group']==a
   assert fac not in facts
   facts[fac]={field:joined[field]==truth[field]for field in truth}
   for arm,pred in [('joint',joined),('split',split)]:
    both=all(value!=None for value in pred.values())
    slot=None if pred not in src['candidates']else src['candidates'].index(pred)
    assert ref[k][arm]['pred']==selected[k][arm]['pred']==pred,(k,arm)
    assert ref[k][arm]['pick']==slot==selected[k][arm]['index']
    assert ref[k][arm]['read']==int(both)
    assert bool(ref[k][arm]['passed'])==(pred==truth)
    for field in truth:
     assert ref[k][arm][field]==int(pred[field]==truth[field])
     weights[arm,field]+=int(pred[field]==truth[field])
    if both:tot[arm,'valid']+=1
    if pred==truth:hit[arm].add(fac);tot[arm,'correct']+=1
  XX=sorted({x for x,y in facts});YY=sorted({y for x,y in facts})
  assert len(facts)==4 and len(XX)==len(YY)==2
  full={arm:len(only)==4 for arm,only in hit.items()}
  assert all(int(full[arm])==r[arm]['perfect'] for arm in full)
  # Actual reuse probabilities by enumerating all 16 ways to pick the context for each fact.
  numerator=0
  for y0,y1,x0,x1 in product(YY,YY,XX,XX):
   success=all(facts[c,ctx]['Count'] and facts[op,col]['Color'] for (c,ctx),(op,col) in zip(zip(XX,[y0,y1]),zip([x0,x1],YY)))
   numerator+=int(success)
  diag=sum(all(u in hit['joint']for u in zip(XX,y)) for y in itertools.permutations(YY))
  assert (r['diag_num2'],r['ind_num16'])==(diag,numerator)
  a1,b1=int(full['joint']),int(full['split'])
  delta=b1-a1
  cell=tuple(src['order'])+(('sold' in XX[0]),('points?' in YY[0]))
  rootdetail.append((cell,[delta,len(hit['split'])-len(hit['joint']),weights['split','Count']-weights['joint','Count'],weights['split','Color']-weights['joint','Color'],2*b1-diag,16*b1-numerator]))
  allcases.append((a1,b1))
 # Do not import the scoring function.
 wins=allcases.count((0,1));loss=allcases.count((1,0))
 tail=Fraction(sum(math.comb(wins+loss,x)for x in range(loss+1)),2**(wins+loss))
 accj=sum(t[0]for t in allcases);accs=sum(t[1]for t in allcases)
 if min(tot['joint','valid'],tot['split','valid'])<122:result='STOP_INSTRUMENT'
 elif accs<22:result='BELOW_PRACTICAL_FLOOR'
 elif tail>Fraction(1,20)or accs<=accj:result='GAIN_NOT_ESTABLISHED'
 else:result='REVIEW_ONLY'
 assert [summary['by_source'][q]for q in ('joint','split','gained','lost','exact_p')]==[accj,accs,wins,loss,float(tail)]
 assert result==summary['route']
 for arm in ['joint','split']:
  assert tot[arm,'valid']==summary['arms'][arm]['readable'] and tot[arm,'correct']==summary['by_world'][arm]
 # Independent resampling distribution using 32 successive one-draw integer sums.
 for i,key in enumerate(('perfect','passed','Count','Color','diag','product')):
  hist={0:1}
  for cell in sorted(set(r[0] for r in rootdetail)):
   x=[y[i] for lab,y in rootdetail if lab==cell];assert len(x)==4
   for _ in range(4):
    n=Counter()
    for old,w in hist.items():
     for diff in x:n[old+diff]+=w
    hist=n
  assert sum(hist.values())==4**32
  quant=[min(v for v in hist if sum(w for s,w in hist.items()if s<=v)*40>=q*4**32)for q in (1,39)]
  assert quant==[summary['intervals'][key][nm]for nm in ('lo','hi')]
  bootstrap[key]=quant
 verify=dict(ok=True,route=result,program=sha(Path(__file__)),labels_from='parse original prompt IDs; numeric balance and lookup re-evaluated independently',raw_sha=seal['outputs'],readout_sha=sha(R/'results.json'),inputs=256,physical_states=128,generated_ids=sum(len(x['gen'])for x in z.values()),four_way=[accj,accs],changed=[wins,loss],upper_p=str(tail),reuse_reconstructions=32*18,integer_bootstrap=bootstrap)
 print(save('checks/independent.json',verify),verify)
if __name__=='__main__':audit()
