"""Compare all 8 weights files to the archived receipts, on CPU only."""
from pathlib import Path
import sys,concurrent.futures
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main():
 prior=read(E/'dream-disagreement-20261216/checks/assets.json')['files']
 todo={}
 for kind in ['M1','Mf1']:
  path=M/kind
  d=read(path/'.done.json')['files']
  for f in ('config.json','generation_config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','model.safetensors.index.json',*sorted(set(read(path/'model.safetensors.index.json')['weight_map'].values()))):
   file=path/f;t=str(file.relative_to(P))
   assert d[f]==prior[t][0];todo[t]=d[f]
 def done(item):
  p,h=item;f=P/p;assert hfile(f)==h,f
  print(p,flush=True);return p,[h,f.stat().st_size,f.stat().st_mtime_ns]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:files=dict(pool.map(done,todo.items()))
 assert len(files)==20
 for f in ['tokenizer.json','tokenizer_config.json','special_tokens_map.json']:
  assert hfile(M/'M1'/f)==hfile(M/'Mf1'/f)
 write(R/'checks/assets.json',dict(files=files,passed=True,manifest={k:hfile(M/k/'.done.json')for k in ('M1','Mf1')},prior=hfile(E/'dream-disagreement-20261216/checks/assets.json'),run=(B/'run-id.txt').read_text().strip()))
if __name__=='__main__':main()
