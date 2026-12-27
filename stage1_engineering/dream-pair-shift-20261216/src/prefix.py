"""Compare real generator prefix renderers with the D1 input template. Tokens and metadata only."""
from pathlib import Path
import ast,sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from transformers import AutoTokenizer
from validate import fn
from types import SimpleNamespace
def main():
 jobs=read(R/'inputs/layouts.json');index=read(R/'inputs/mapping.json')
 train=[json.loads(x)for x in open(B/'run/data/iter1/D1/train.json')]
 shard=F/'src/tsr_shard.py';assert "sr.generate_all_responses(prompts, num_responses=7, type='chat')"in shard.read_text()
 modes={'iter1-current':('M1','eval','genjudge'),'iter1-past':('M0','chat','gen'),'iter1-future-response':('Mf1','chat','gen')}
 paths=[shard,Path(__file__)];out={}
 for stage,(model,key,mode)in modes.items():
  for j in range(8):
   log=B/'run/logs'/(stage+'.shard'+str(j)+'.json');a=read(log)['argv'];paths.append(log)
   assert a[a.index('tsr_shard')+1]==mode and Path(a[a.index('--model')+1]).name==model
  file=s_sources[key];paths.append(file)
  param=[k for k in ast.walk(ast.parse(file.read_text())) if isinstance(k,ast.Call)and ast.unparse(k.func)=='SamplingParams'];assert len(param)==1
  p={k.arg:ast.unparse(k.value)for k in param[0].keywords};assert p['stop']=='self.tokenizer.eos_token'and 'ignore_eos'not in p
  title=fn(file,'construct_chat_eval',{});render=fn(file,'format_chat',{})
  tok=AutoTokenizer.from_pretrained(M/model,local_files_only=True,trust_remote_code=False)
  assert tok.eos_token_id==128001 and tok.bos_token_id==128000
  fake=SimpleNamespace(tokenizer=tok)
  tall=collections.Counter()
  for i,x in jobs.items():
   r=train[index[i]['raw_index_zero_based']];tokens=x['prefix']+[27,91,78191,91,397]
   c=title(fake,r['prompt'],'chat');f=render(fake,c)
   tall['same_conversation']+=int(c==r['chosen'][:-1])
   inp=tok.encode(f,add_special_tokens=True);stem=tok.encode(f,add_special_tokens=False)
   tall['looks_like_BOS']+=int(inp[0]==128000);tall['same_with_default_tokenization']+=int(tokens==inp)
   tall['same_pre_BOS_and_cut']+=int(tokens[1:]==stem)
   same=tokens==[128000]+stem[:-5][-512:]+stem[-5:]
   tall['same_after_training_boundary']+=int(same)
   tall['same_with_manual_BOS']+=int(tokens==[128000]+stem)
   tall['count']+=1
  out[stage]=dict(checks=tall,model=model,sampling_params=p)
  print(stage,tall)
 receipt=dict(roles=out,real_token_cache_unavailable=True,files={str(p.relative_to(P)):hfile(p)for p in paths})
 write(R/'checks/source-render.json',receipt)
if __name__=='__main__':main()
