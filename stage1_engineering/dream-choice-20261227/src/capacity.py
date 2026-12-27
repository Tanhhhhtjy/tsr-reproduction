from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from intake_v0 import *
def audit():
 data,proof=check()
 assert read('checks/safety.json')==dict(**proof,bindings=dict(pins))
 save('checks/input-attempt.json',dict(script=sha(R/'src/intake_v0.py'),layout=sha(R/'src/layout.py'),
   observation='INPUT_GUARD',at_safety_write=datetime.datetime.fromtimestamp((R/'checks/safety.json').stat().st_mtime,datetime.timezone.utc).isoformat(),
   kind='local assert len(ids)<2048; tokenizer warning 2435>2048',status=1,model_loaded=False,raw_positions=0))
 tok,d=setup()
 from tokenizers import Tokenizer
 native=Tokenizer.from_file(str(M/'tokenizer.json'))
 config=read(M/'config.json');meta=read(M/'tokenizer_config.json')
 assert tok.model_max_length==meta['model_max_length']==2048
 assert config['max_position_embeddings']==131072 and config['rope_scaling']['original_max_position_embeddings']==8192
 assert not native.truncation
 lens=[];rows={}
 for u,(q,a)in data.items():
  hashes=[]
  for w in ('pass','fail'):
   t=tok.apply_chat_template([{'role':'system','content':d['system']},{'role':'user','content':d['prompt'].format(q=q,a=a,word=w)}],tokenize=False,add_generation_prompt=True)
   assert q in t and a in t
   b=tok.encode(t,verbose=False,truncation=False)
   assert b==native.encode(t).ids and tok.decode(b,clean_up_tokenization_spaces=False)==tok.bos_token+t
   assert b[0]==128000 and tok.decode(b[-10:]).endswith('<|assistant|>\n')
   hashes.append(digest(canon(b)));lens.append(len(b))
  rows[u]=hashes
 assert len(set(sum(rows.values(),[])))==len(lens)==834 and lens[::2]==lens[1::2]
 rec=dict(instances=len(rows),natural_tokens_min=min(lens),natural_tokens_max=max(lens),total_tokens=sum(lens),
   positions_above_2048=sum(t>2048 for t in lens),positions_not_lt_2048=sum(t>=2048 for t in lens),
   model_window=config['max_position_embeddings'],initial_rope_window=config['rope_scaling']['original_max_position_embeddings'],
   tokenizer_warning=meta['model_max_length'],ids_equal_and_lossless_decodes=834,inputs=save('checks/native-fingerprints.json',rows))
 save('checks/capacity.json',rec);print(rec)
if __name__=='__main__':audit()
