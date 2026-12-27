"""Score only after complete generation under the locked cardinality, slot and readout rules."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def ending(text,domain,stopped):
 if not stopped:return None
 s=text.rstrip().rstrip(' \t\n\r.!`*')
 m=re.search(r'(?:^|[\s=:`*])([0-9]{1,3}|[A-Z])\Z',s)
 if not m:return None
 v=m[1]
 if domain=='math':
  return v if v.isdigit()and str(int(v))==v else None
 if domain=='rule':return v if v.isalpha()else None
 raise AssertionError
def mentions(a,t):return bool(re.search(r'(?<![a-zA-Z0-9_])'+re.escape(a)+r'(?![a-zA-Z0-9_])',t))
def test():
 tests=[('483','483'),('x=483.','483'),('**483**','483'),(' `483`!','483'),('483 tokens',None),('results: 300.0',None),('the value: 2024',None),('x000',None),('03',None),('answer is -42.',None),('4/31',None),('0','0'),('1423',None),('A',None)]
 for s,v in tests:assert ending(s,'math',True)==v and ending(s,'math',False)==None
 for s,v in [('A','A'),('Box 27: J.','J'),('ABC.',None),('b',None),('key: **B**','B'),('123',None),('A or B','B')]:assert ending(s,'rule',True)==v
 assert not mentions('A','As')and not mentions('B','AB')and not mentions('3','321')and mentions('S','S.')
 return len(tests)+11
def comparison(a,b):
 assert len(a)==len(b)
 g=sum(not x and y for x,y in zip(a,b));l=sum(x and not y for x,y in zip(a,b))
 return dict(start=sum(a),end=sum(b),kept=sum(a)-l,gain=g,loss=l,neither=len(a)-sum(a)-g,p=sum(math.comb(g+l,j) for j in range(g,g+l+1))/2**(g+l))
def summarize(z):
 n=len(z);v=sum([a['views'] for a in z],[])
 return dict(sources=n,questions=len(v),readable=sum(q['value'] is not None for q in v),stopped=sum(q['stop']for q in v),exact=sum(q['exact']for q in v),exact_correct=sum(q['exact'] and q['win'] for q in v),correct=sum(q['win']for q in v),
      usable_wrong=sum(q['choice']=='wrong'for q in v),other=sum(q['choice']=='outside' for q in v),missing=sum(q['choice']=='missing'for q in v),
      dual_mentions=sum(q['both']for q in v),no_foil_wins=sum(q['win']and not q['both']for q in v),
      lower=sum(a['success']for a in z),upper=sum(a['possible']for a in z),
      both_strict=sum(all(q['exact']and q['win'] for q in a['views'])for a in z),
      vs_check=comparison([a['check']for a in z],[a['success']for a in z]),
      per_question=comparison([q['check']for q in v],[q['win']for q in v]))
def judge(r,base_ok):
 instrument=r['all']['readable']>=122 and min(r[k]['readable']for k in ['rule','math'])>=61
 a=r['all']['vs_check']
 c=dict(native_instrument=base_ok,answer_instrument=instrument,math=r['math']['lower']>=22,rule=r['rule']['lower']>=22,pooled_net=a['gain']>a['loss'],p=a['p']<=.05,no_decrease=all(r[k]['vs_check']['gain']>=r[k]['vs_check']['loss']for k in ['rule','math']))
 return c,('STOP_INSTRUMENT' if not(instrument and base_ok)else'REVIEW_ONLY'if all(c.values())else'STOP_SOLVE_CONTENT')
def main():
 protocol()
 bundle=read('raw/outputs.json')
 assert bundle['protocol']==sha(R/'protocol.json')and len(bundle['rows'])==bundle['n']==128
 assert bundle['jobs']==sha(R/'inputs/jobs.json')
 for k,h in bundle['receipts'].items():assert sha(R/k)==h
 pred={x['uid']:x for x in bundle['rows']}
 assert set(pred)==set(read('inputs/jobs.json'))
 base=read(S/'summary.json')
 assert base['protocol']==version and read(S/'checks/independent.json')['verified']
 bind(S/'checks/sources.json',base['rows'])
 score=read(S/'checks/sources.json')
 results={};ids=read('private/key.json');gold=source('private/controls.json')
 for k in gold:
  q=gold[k];c,d=q['kind'],q['domain'];views=[]
  for j,key in enumerate(ids[k]):
   out=pred[key];t=out['text']
   stop=out['finish']=='stop';v=ending(t,d,stop)
   right=q['answers'][j];wrong=q['answers'][1-j]
   picked='correct' if v==right else 'wrong'if v==wrong else 'missing'if v==None else 'outside'
   xx=re.findall('[0-9]+',q['questions'][j]);exchange=None
   if d=='math':
    m,n=map(int,xx);exchange=any(m//10**k%10+n//10**k%10>=10 for k in [0,1])if c=='sum'else any(m//10**k%10<n//10**k%10 for k in [0,1])
   views.append(dict(uid=key,stop=stop,value=v,choice=picked,win=(v==right),check=score[k]['native']['each'][j],both=mentions(right,t)and mentions(wrong,t),
                     exact=bool(stop and v!=None and t.strip()==v),carry_or_borrow=exchange))
  results[k]=dict(domain=d,kind=c,views=views,check=all(x['check']for x in views),success=all(x['win']for x in views),possible=all(x['win']or x['choice']=='missing'for x in views))
 groups={k:summarize([w for w in results.values()if k in ['all',w['kind'],w['domain']]])for k in ['all','math','rule','sum','left','box','bin']}
 flags,decision=judge(groups,base['conditions']['instrument'])
 carry={}
 for tag in (True,False):
  h=[u for g in results.values()for u in g['views']if u['carry_or_borrow']==tag]
  carry[str(tag)]=dict(questions=len(h),wins=sum(x['win']for x in h),native_wins=sum(x['check']for x in h))
 p=save('checks/decisions.json',results)
 r=dict(decision=decision,conditions=flags,groups=groups,carry=carry,raw=sha(R/'raw/outputs.json'),protocol=sha(R/'protocol.json'),control=sha(S/'summary.json'),per_source=p,output_tokens=sum(len(r['gen'])for r in pred.values()),elapsed=bundle['elapsed'])
 save('summary.json',r)
 print(decision,flags,groups['all'])
if __name__=='__main__':main()
