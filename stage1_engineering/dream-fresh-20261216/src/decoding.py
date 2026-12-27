from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from transformers import AutoTokenizer
def main(stage):
 protocol()
 arms=A if stage=='gen' else J
 seal=read(R/'checks'/f'{stage}-seal.json')
 assert set(seal)==set(arms)
 token=AutoTokenizer.from_pretrained(M/'M1',local_files_only=True,trust_remote_code=False)
 end=set(read(M/'M1'/'generation_config.json')['eos_token_id'] if isinstance(read(M/'M1'/'generation_config.json')['eos_token_id'],list) else [read(M/'M1'/'generation_config.json')['eos_token_id']])
 totals={}
 for a in arms:
  assert seal[a]==hfile(receipt(a))
  ok=collections.Counter();n=0
  for row in read(receipt(a))['rows']:
   ids=row['token_ids'];n+=len(ids)
   t=token.decode(ids,skip_special_tokens=True,clean_up_tokenization_spaces=False)
   assert t==row['text'] and digest(t)==row['output_hash']
   if row['finish']=='stop':
    assert ids[-1] in end|{token.eos_token_id} or row['stop'] is not None
    ok['terminal_token_'+str(ids[-1])]+=1
   else:assert len(ids)==1024;ok['limit']+=1
  totals[a]=dict(verified=sum(ok.values()),tokens=n,termination=dict(ok))
 write(R/'checks'/f'{stage}-detokenized.json',dict(totals=totals,hashes=seal,source=hfile(Path(__file__)),eos=list(sorted(end))))
 print('verified raw tokens',sum(t['tokens'] for t in totals.values()),'outputs',sum(t['verified'] for t in totals.values()))
if __name__=='__main__':main(sys.argv[1])
