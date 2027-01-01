from pathlib import Path
import sys,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
from makeplan import make
from rejudge import render,coords,reread,pp
from statistics_m2 import compare_group,describe
def run():
 guard();random.seed(592)
 for rep in range(3):
  q='A silent test? \n"Δ"';a='a'*rep;b='abc\t中?'+('ten '*rep)
  v=make(q,a,b);k,t,m=render(q,a,b)
  assert v['key']==k and v['ids']==t and v['mask']==m
 evidence={'render_byte_comparisons':3}
 code=OLD/'next-step-audit/gsm.py'
 assert file(code)=='c4cebd17461b240c7db0411fee935df2816fffb799a34ef46f64139274f5cf93'
 fingerprint=code.read_text().split('def paragraph(')[1].split('def probe(')[0]
 assert (POST/'tail_type.py').read_text().split('def paragraph(')[1]==fingerprint
 evidence['tail_source']=file(code)
 from gsm_diagnostic import traced
 from tail_type import type0
 parser=sc.gsm_parser().automatic
 controls=old_panels()
 for actor in CONTROL:
  base=list(rows(source_result(actor,'extraction-audit')))
  saved=controls[actor]['GSM8K']
  assert saved['sha256']==file(source_result(actor,'gsm8k'))
  assert controls[actor]['IFEval']['sha256']==file(source_result(actor,'ifeval'))
  ts=collections.Counter();seen=collections.Counter()
  for g,t in zip(results_by(actor,'GSM8K'),base,strict=True):
   assert t['output']==g['output_sha256']
   d,ans=traced(parser,g['text'])
   for key in d:assert d[key]==t[key]
   ts[type0(g['text'])]+=1;seen[t['state']]+=1
  assert sum(ts.values())==600 and seen['U']==saved['unknown'] and seen['Y']==saved['correct']
  evidence[actor]=dict(tails=ts,states=seen)
 assert len(set(r['uid'] for r in rows(F/'arm-5.jsonl')))==338
 for st in ['Score A: 3\nScore B: 2','Reason in one line. Score A: 5. Score B: 1.', 'Score A: 3\nScore B: 3.1','Score B: 1\nScore A: 1','Score A: 0\nScore B: 4','Score A: 3\nScore A: 1\nScore B: 2','no numeric grade']:
  seq=pp.encode(st)+[151645]
  assert coords(seq)==pp.read_marks(seq)
 evidence['coord_cases']=7
 s=[]
 for z in range(2):
  row=[]
  for i in range(459):
   outa=dict(text='A'*(i*9%2800),stop='EOS'if i%14 else'CAP')
   outb=dict(text='B'*(i*11%2650),stop='EOS')
   if i%12==0:outb=outa
   f=[random.random()*5,random.random()*5]if i%19 else None
   g=[random.random()*5,random.random()*5]
   ref=sc.direction(outa,outb,f,g)
   trial=second.route(outa,outb,f,g)
   second.same(ref,trial)
   row.append(dict(**ref,agreement='test'))
  describe(row);s.append(row)
 r=compare_group(s,10000);evidence['confidence_witness']=r
 for f in POST.glob('*.py'):compile(f.read_text(),str(f),'exec')
 assert 0<r['raw_win']['point']<1
 print('post-report independent checks',len(s[0])*len(s),'readout',evidence['coord_cases'],'control CI',r['residual']['ci95'])
 dump(V/'cpu-synthetic.json',evidence)
if __name__=='__main__':run()
