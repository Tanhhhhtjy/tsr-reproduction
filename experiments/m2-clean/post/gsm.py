"""Pinned SelfSelect extractor. Gold isolated until terminal text SHA and prediction offsets are sealed."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
from fractions import Fraction
def predict():
 parser=sc.gsm_parser()
 z=read(V/'decoded.json')
 for m in MODELS:
  assert z['panels'][m]['sha256']==file(O/'gen'/f'{m}.jsonl')
  tape=[]
  for r in results_by(m,'GSM8K'):
   raw=r['text'];assert th(raw)==r['output_sha256']
   out=parser.automatic(raw)
   if out:
    i,j=out['start'],out['end']
    assert 0<=i<j<=len(raw)
    assert norm(raw[i:j])==out['normalized_rational']
   tape.append({'key':r['key'],'index':r['index'],'text_sha256':th(raw),'automatic':out})
  save_rows(O/'gsm-pred'/f'{m}.jsonl',tape)
 dump(V/'pred-seal.json',hashes((O/'gsm-pred').glob('*.jsonl')))
def run():
 guard();predict()
 import pyarrow.parquet as pq
 s=protocol()['inference']['panels']['data']['GSM8K'];assert file(s['path'])==s['sha256']
 table=pq.read_table(s['path'],columns=['question','answer'],use_threads=False).to_pylist()
 index=sorted(range(len(table)),key=lambda k:th('gen-guard:20261123:GSM8K:'+str(k)))[200:800]
 totals={}
 for m in MODELS:
  p=O/'gsm-pred'/f'{m}.jsonl'
  assert file(p)==read(V/'pred-seal.json')[artifact(p)]
  pairs=[];manual=[]
  for k,v,o in zip(index,results_by(m,'GSM8K'),rows(p),strict=True):
   assert v['index']==o['index']==k and th(table[k]['question'])==v['question_sha256'] and o['text_sha256']==v['output_sha256']
   ref=table[k]['answer']
   assert ref.count('####')==1
   truth=norm(ref.partition('####')[2])
   item=sc.gsm_eval(v['text'],ref)
   ans=o['automatic']
   if ans:
    explicit=norm(v['text'][ans['start']:ans['end']])
    ok=Fraction(explicit)==Fraction(truth)
    assert item['prediction']==explicit
   else:
    ok=False;assert item['prediction']is None
   assert ok==item['exact']and bool(ans)==item['parsed']
   manual.append(ok)
   pairs.append(dict(key=v['key'],index=k,output=o['text_sha256'],gold_digest=th(truth),**item))
  out=O/'gsm8k'/f'{m}.jsonl';save_rows(out,pairs)
  a=sum(t['exact']for t in pairs);u=sum(not t['parsed']for t in pairs)
  assert a==sum(manual)and len(manual)==600
  totals[m]=dict(n=600,correct=a,unknown=u,coverage=(600-u)/600,exact=a/600,upper_including_unknown=(a+u)/600,sha256=file(out))
  print(m,a,'/600 unparsed',u)
 dump(V/'gsm8k.json',dict(models=totals,agreement=2*600,pin=file(SS/'src/metrics.py'),pred_seal=file(V/'pred-seal.json')))
if __name__=='__main__':run()
