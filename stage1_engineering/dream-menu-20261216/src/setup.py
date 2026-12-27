"""CPU only. No access to the original task ballots. Freeze all 432 physical layouts."""
from pathlib import Path
import sys,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
import ast
from transformers import AutoTokenizer
J=E/'dream-disagreement-20261216'
def fixtures():
 asts=ast.parse((J/'src/design.py').read_text())
 only=ast.Module([x for x in asts.body if isinstance(x,ast.FunctionDef) and x.name=='example'],type_ignores=[])
 d={};exec(compile(only,'mechanical_fixture','exec'),d);return d['example']()
def main():
 assert hfile(J/'protocol.json')=='61deb896db3c77d132b19bcb51be4150445c39f05a7dd14f2ec6093a0065c1e7'
 token=AutoTokenizer.from_pretrained(models['read'],trust_remote_code=False,local_files_only=True)
 assert hfile(J/'raw/verify.json')=='45130e66728c883eb1a0cb8e402377921467508711ac5af308a9c3d56860a0d2'
 raw=read(J/'raw/verify.json');w=fixtures();original={(r['id'],r['slot']):r for r in raw['rows'] if r['id'] in w}
 assert len(original)==72 and len(w)==36
 doc=read(J/'protocol.json');sysmsg=doc['system']
 base='FSN';words=dict(F='FIRST',S='SECOND',N='NEITHER')
 def menu(k):return '\nor\n'.join('Verdict: '+words[x] for x in k)
 def serialize(s):return token.apply_chat_template([dict(role='system',content=sysmsg),dict(role='user',content=s)],tokenize=False,add_generation_prompt=True)
 encode=lambda s:token.encode(s,add_special_tokens=False)
 common=encode('Verdict:');tails={k:encode(' '+s) for k,s in words.items()}
 assert common==[10351,8644,25] and tails==dict(F=[35913],S=[69795],N=[8014,64360])
 for k,s in words.items():assert encode('Verdict: '+s)==common+tails[k]
 src=read(J/'inputs/verify.json')
 jobs=[];index={}
 for row in src:
  i,o,s=row['id'],row['slot'],row['q']
  if i not in w:continue
  ref=original[i,o];q=w[i]
  assert s.endswith(menu(base)) and s.count(menu(base))==1
  assert o in ['DBH','DHB']
  assert f"User request\n<<<\n{q['q']}\n>>>" in s and f"First answer\n<<<\n{q[o[1]]}\n>>>" in s and f"Second answer\n<<<\n{q[o[2]]}\n>>>" in s and 'Separate working draft' not in s
  assert ref['token_ids'][:4]==common+tails['F'] and token.encode(serialize(s))==ref['prompt_ids']
  fixed=s[:-len(menu(base))];index[i+'-'+o]=digest(fixed)
  for x in itertools.permutations(base):
   k=''.join(x);a=fixed+menu(k);prompt=serialize(a)
   seq=token.encode(prompt)
   assert seq==token.encode(prompt+'Verdict:')[:-3] and token.encode(prompt+'Verdict:')[-3:]==common
   if k==base:assert seq==ref['prompt_ids']
   jobs.append(dict(i=i,order=o[1:],menu=k,tokens=seq,sha=digest(prompt)))
 assert len(jobs)==len({v['sha'] for v in jobs})==432
 # One intact block per presentation, 6 permutations in a batch.
 assert all(len(set((r['i'],r['order']) for r in jobs[j:j+6]))==1 for j in range(0,432,6))
 p=R/'inputs/fixtures.json'
 write(p,w);write(R/'inputs/layouts.json',jobs)
 x=dict(n=len(jobs),base_verified=len(index),control_input_hashes=index,longest=max(len(x['tokens']) for x in jobs),shortest=min(len(x['tokens']) for x in jobs),passed=True)
 assert x['longest']+4<=512
 write(R/'checks/binding.json',x)
 print('layouts',len(jobs),x['longest'],x['shortest'])
 if sys.argv[-1]!='seal':return
 assert not (R/'protocol.json').exists()
 sources=[J/f for f in ['inputs/verify.json','raw/verify.json','protocol.json','src/design.py','checks/assets.json','src/drive.py']]+[R/'checks/binding.json',R/'inputs/fixtures.json',R/'inputs/layouts.json',P/'analysis'/R.name/'DECISION.md']+sorted((R/'src').glob('*.py'))
 assert hfile(R/'src/drive.py')==hfile(J/'src/drive.py')
 pins={str(s.relative_to(P)):hfile(s) for s in sources}
 conf=dict(state='FROZEN',model='M1',tasks=['read'],stage='posthoc_mechanism_only',pins=pins,words=words,common=common,branches=tails,batch=6,layout=512,batches=72,replicate=0,mask_probe=0,sampling=False,allow_new_text=False,training=False,external=False,engine='transformers 4.46.3 torch 2.5.1+cu124 bf16 sdpa',statistics='DECISION.md; default FSN must reproduce all 72 original FIRST branch tokens for interpretation; condition on the observed common prefix. No ranking on real questions or trial revision.')
 write(R/'protocol.json',conf)
 w=dict(at=utc(),sha256=hfile(R/'protocol.json'));write(R/'freeze.json',w)
 write(R/'checks/read-allow.json',dict(safety_ok=True,source='Synthetic add/subtract and box colour controls only, both orders',protocol=w['sha256'],n=len(jobs)))
 print(w)
if __name__=='__main__':main()
