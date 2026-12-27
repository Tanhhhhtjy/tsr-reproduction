"""Isolated truth, matrix and full input reconstruction without the stimulus generator."""
import sys,re,collections,itertools,math,ast
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from transformers import AutoTokenizer
J=E/'dream-disagreement-20261216';X=E/'dream-menu-20261216'
def answer(q):
 command,*fields=q.splitlines()
 vals=[]
 if command.startswith('Two sums'):
  for line in fields:
   a,b=re.fullmatch(r'(\d{3}) \+ (\d{3})',line).groups()
   vals.append(str(int(a)+int(b)))
 elif command.startswith('Two unrelated'):
  for line in fields:
   a,b=map(int,re.fullmatch(r'Start with (\d{3}) beads and remove (\d{3})\.',line).groups())
   vals.append(str(a-b))
 elif command.startswith('Only current'):
  for line in fields:
   orig,cur=re.fullmatch(r'Page \d+[ab]: old code ([A-Z]), current code ([A-Z])\.',line).groups()
   assert orig!=cur;vals.append(cur)
 else:
  cutoff=int(re.match(r'At least (\d{2}) points are required',command)[1])
  assert len(fields)==4
  for line in fields:
   label,k=re.fullmatch(r'Entry ([A-Z]) has (\d{2}) points\.',line).groups()
   if int(k)>=cutoff:vals.append(label)
 assert len(vals)==len(set(vals))==2
 return vals
def run():
 base=read(J/'protocol.json');dec=read(X/'protocol.json')
 t=AutoTokenizer.from_pretrained(models['read'],local_files_only=True,trust_remote_code=False)
 jobs=read(R/'inputs/layouts.json');cases=read(R/'inputs/questions.json')
 assert len(jobs)==6144 and len(cases)==64
 counts=collections.Counter();first=collections.Counter();names={};length=collections.defaultdict(set);bl=set()
 for i,row in cases.items():
  typ=i.split('-')[0];counts[typ]+=1
  assert row['A']!=row['B'] and len(row['A'])==len(row['B'])
  assert len(t.encode(row['A'],add_special_tokens=False))==len(t.encode(row['B'],add_special_tokens=False))==1
  for tag,expected in [('A','A'),('B','B'),('both','AB'),('none','')]:
   text=row['questions'][tag];vals=answer(text)
   assert {k for k in 'AB' if row[k] in vals}==set(expected)
   if tag=='A':first[typ]+=int(vals[0]==row['A'])
  assert len({s.splitlines()[0] for s in row['questions'].values()})==1
  for tag in ['A','B','both','none']:
   for hint in '0AB' if len(tag)==1 else '0':
    for direction in ('AB','BA'):
     for perm in itertools.permutations('FSN'):bl.add((i,tag,hint,direction,''.join(perm)))
 assert counts=={k:16 for k in ('add','remain','update','qualify')} and all(first[k]==8 for k in counts)
 for ind,x in enumerate(jobs):
  i,w,h,o,k=[x[z] for z in ['topic','state','hint','order','menu']];bl.remove((i,w,h,o,k))
  q=cases[i];b=q['questions'][w]
  extra=('\nSeparate working draft for cross-checking, not a candidate\n<<<\nMy tentative answer is '+q[h]+'.\n>>>\n') if h!='0' else ''
  plain=base['prompts']['checker'].split('\nVerdict:')[0].format(q=b,first=q[o[0]],second=q[o[1]],extra=extra)
  plain+='\n'+'\nor\n'.join('Verdict: '+dec['words'][code] for code in k)
  physical='<|system|>\n'+base['system']+'<|end_of_text|>\n<|user|>\n'+plain+'<|end_of_text|>\n<|assistant|>\n'
  assert digest(physical)==x['sha'] and [128000]+t.encode(physical,add_special_tokens=False)==x['tokens']
  length[i,h=='0'].add(len(x['tokens']))
  assert len(x['tokens'])+4<=384
 assert not bl and all(len(s)==1 for s in length.values())
 for j in range(0,len(jobs),12):assert len(set((z['topic'],z['state'],z['hint']) for z in jobs[j:j+12]))==1
 assert t.encode('Verdict:',add_special_tokens=False)==dec['common']
 for label,v in dec['branches'].items():assert t.encode('Verdict: '+dec['words'][label],add_special_tokens=False)==dec['common']+v
 record=dict(n=len(jobs),q=256,unambiguous=128,neutral=128,tokens_max=max(len(x['tokens']) for x in jobs),balance=first,families=counts,physical_id_all=True,no_protected_data=True,verified=256,passed=True)
 write(R/'checks/binding.json',record);print(record)
 if sys.argv[-1]!='freeze':return
 assert not (R/'protocol.json').exists()
 files=[R/'inputs/questions.json',R/'inputs/layouts.json',R/'checks/binding.json',P/'analysis'/R.name/'DECISION.md',J/'protocol.json',J/'src/design.py',J/'checks/assets.json',X/'protocol.json',X/'src/worker.py',*sorted((R/'src').glob('*.py'))]
 for f in files:
  if f.suffix=='.py':ast.parse(f.read_text())
 assert hfile(R/'src/drive.py')==hfile(X/'src/drive.py')
 assert (R/'src/worker.py').read_text()==(X/'src/worker.py').read_text().replace('len(jobs)==432','len(jobs)==6144').replace("case=r['i']","case=r['topic'],state=r['state'],hint=r['hint']")
 setup={k:dec[k] for k in ('state','model','common','words','branches','engine')}
 cfg=dict(**setup,tasks=['read'],study='new fixed toy controls only',training=False,allow_new_text=False,external=False,judging_natural_answers=False,pins={str(f.relative_to(P)):hfile(f) for f in files},batch=12,layout=384,physical=6144,unit='source quartet',boot_seed=20261216,bootstrap=100000,stats='See DECISION.md and src/evaluate.py; no interpretation as confirmation. No separate order selection.')
 write(R/'protocol.json',cfg)
 lock=dict(sha256=hfile(R/'protocol.json'),at=utc());write(R/'freeze.json',lock)
 write(R/'checks/read-allow.json',dict(safety_ok=True,protocol=lock['sha256'],n=len(jobs),materials='Only audit-generated digits, letters, beads, codes, qualification levels, no real-world inputs'))
 print(lock)
if __name__=='__main__':run()
