"""Audit the exact return branches of the pinned extractor. No answer is regraded."""
from pathlib import Path
import sys,collections,inspect,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
branches={43:'empty',47:'no_number_in_last480',50:'uncertainty_or_connector',51:'tail_punctuation_or_operator',
          52:'time_ratio_or_fraction',53:'mixed_fraction',56:'end_or_marker',58:'invalid_number',
          62:'conflicting_explicit_answer',63:'invalid_marked_number',64:'parsed'}
def traced(automatic,text):
 details={}
 def tracer(frame,signal,arg):
  if frame.f_code is not automatic.__code__:return None
  if signal=='return':
   line=frame.f_lineno
   reason=branches[line]
   x=frame.f_locals
   if line==51 and len(x['hi'])>95:reason='suffix_longer_than_95'
   if line==56:reason='illegal_ending' if not x['endonly']else 'missing_conclusion_cue'
   details['line']=line;details['branch']=reason
   details['after_number']=len(x['hi'])if 'hi'in x else None
  return tracer
 old=sys.gettrace()
 try:
  sys.settrace(tracer);got=automatic(text)
 finally:sys.settrace(old)
 assert (got is not None)==(details['branch']=='parsed')
 return details,got
def token_hashes(t):
 # Only lexical mentions, not an alternative final-answer extractor.
 for z in re.finditer(r'(?<![0-9.])[-−+]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?![0-9])',t):
  yield th(norm(z[0]))
def describe(g):
 return dict(n=len(g),outcomes=dict(collections.Counter(t['state']for t in g)),first_reasons=dict(collections.Counter(t['branch']for t in g)),
  tail_gt95=sum(t['after_number'] is not None and t['after_number']>95 for t in g),
  mention=sum(t['contains_gold']for t in g),
  unparsed_contains_gold=sum(t['contains_gold']and t['state']=='U'for t in g),
  unparsed_contains_gold_not_in_question=sum(t['contains_gold']and not t['in_question'] and t['state']=='U'for t in g),
  mismatch_contains_gold=sum(t['contains_gold']and t['state']=='W'for t in g),
  tail_marker=sum(t['marker']for t in g),confidence=sum(t['confidence']for t in g))
def audit():
 guard();protocol()
 z=read(V/'gsm8k.json')
 f=sc.gsm_parser().automatic;assert inspect.getsourcelines(f)[1]==38 and file(SS/'src/metrics.py')==z['pin']
 prompts={i['key']:set(token_hashes(i['q']))for i in load_tasks()if i['dataset']=='GSM8K'}
 assert len(prompts)==600
 models={};total={}
 for m in CONTROL:
  saved=list(rows(source_result(m,'extraction-audit')))
  for item,rec in zip(saved,results_by(m,'GSM8K'),strict=True):
   assert item['index']==rec['index'] and item['output']==rec['output_sha256']
   det,t=traced(f,rec['text'])
   assert all(item[k]==v for k,v in det.items())and bool(t)==(item['state']!='U')
  models[m]=saved;total[m]=describe(saved)
 for m in MODELS:
  strict=O/'gsm8k'/f'{m}.jsonl'
  assert file(strict)==z['models'][m]['sha256']
  rowsout=[]
  for student,out,pre in zip(results_by(m,'GSM8K'),rows(strict),rows(O/'gsm-pred'/f'{m}.jsonl'),strict=True):
   text=student['text']
   assert student['key']==out['key']==pre['key']and th(text)==out['output']==pre['text_sha256']
   details,got=traced(f,text)
   assert got==pre['automatic']and bool(got)==out['parsed']
   state='U' if not got else 'Y'if out['exact']else 'W'
   gold=out['gold_digest']
   rowsout.append(dict(key=out['key'],index=out['index'],state=state,output=out['output'],**details,
       contains_gold=gold in set(token_hashes(text)),in_question=gold in prompts[out['key']],
       marker=bool(re.search(r'(?i)\b(?:remember|always|double[- ]check|keep in mind|note that|make sure|be sure)\b',text[-240:])),
       confidence=bool(re.search(r'(?i)\bconfidence\s*:',text[-240:]))))
  assert len(rowsout)==600
  models[m]=rowsout;total[m]=describe(rowsout)
  assert total[m]['outcomes']['U']==z['models'][m]['unknown']and total[m]['outcomes']['Y']==z['models'][m]['correct']
  if m!='M1':
   c=collections.Counter()
   for t,v in zip(models['M1'],rowsout,strict=True):
    assert t['index']==v['index']
    c[t['state']+'_'+v['state']]+=1
   total[m]['from_M1']=dict(c)
  output=O/'extraction-audit'/f'{m}.jsonl';save_rows(output,rowsout)
  total[m]['source']=file(output)
  print(m,'parsed/wrong/unresolved',total[m]['outcomes'],'most-frequent reasons',sorted(total[m]['first_reasons'].items(),key=lambda w:-w[1])[:4])
 formula=dict(provenance=file(V/'gsm8k.json'),original=file(SS/'src/metrics.py'),abstention='first rejecting branch on original function return, not all applicable branches',
   findings=total,legend={'U':'no automatic result','Y':'automatic matches gold','W':'numeric result mismatches gold'},
   caution='Post hoc description of frozen extractor behavior only. A numeric mention is neither an answer nor a correctness decision.',
   surface='Trailing heuristic markers measured over the last 240 code points. Numeric mentions are matched without checking referent or unit, on the full response.')
 dump(V/'gsm-readability.json',formula)
if __name__=='__main__':audit()
