"""Programmatically controlled stimuli, no reference to natural-task records."""
from pathlib import Path
import sys,random,ast,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
J=E/'dream-disagreement-20261216'
def phrasing():
 t=ast.parse((J/'src/design.py').read_text())
 return dict((x.targets[0].id,ast.literal_eval(x.value)) for x in t.body if isinstance(x,ast.Assign) and x.targets[0].id in ['PROMPT','EXTRA'])
def cases():
 out={}
 tags='GHJKLMPRTVWY'
 for family in ('add','remain','update','qualify'):
  for j in range(16):
   name=f'{family}-{j:02}';r=random.Random(int(digest('iso-20261216 '+name),16))
   if family in ('add','remain'):
    ns=r.sample(range(421,700),4)
    first=[r.randrange(160,305),r.randrange(160,305)] if family=='add' else [r.randrange(802,984),r.randrange(802,984)]
    assert all(100<=abs(x-y)<1000 for x in first for y in ns)
   else:
    ns=r.sample(tags,4)
   a,b,c,d=map(str,ns);tasks={}
   before=[r.randrange(11,43),r.randrange(11,43)];after=[r.randrange(60,95),r.randrange(60,95)]
   for state in ['A','B','both','none']:
    xa=state in ['A','both'];xb=state in ['B','both']
    vals=[a if xa else c, b if xb else d]
    rev=[c if xa else a, d if xb else b]
    # Shuffle the two lines between sources, unchanged between worlds per source.
    arr=[0,1] if j%2==0 else [1,0]
    if family=='add':
     lines=[f"{first[t]} + {int(vals[t])-first[t]}" for t in arr]
     q="Two sums are listed below. Give the value of either one. Return just one number.\n"+'\n'.join(lines)
    elif family=='remain':
     lines=[f"Start with {first[t]} beads and remove {first[t]-int(vals[t])}." for t in arr]
     q="Two unrelated bead counts are given below. Give the remaining number of beads for either one. Return just one number.\n"+'\n'.join(lines)
    elif family=='update':
     lines=[f"Page {j+1}{rnum}: old code {rev[t]}, current code {vals[t]}." for rnum,t in zip(('a','b'),arr)]
     q="Only current codes are valid. Give the current code of either page below. Return just one letter.\n"+'\n'.join(lines)
    else:
     lines=[]
     for t in arr:
      left=[a,c] if t==0 else [b,d]
      if (j//2+t)%2:left.reverse()
      lines.extend(f"Entry {label} has {after[t] if label==vals[t] else before[t]} points." for label in left)
     q=f"At least {45+j%10} points are required to qualify. Give the code of either qualifying entry. Return just one letter.\n"+'\n'.join(lines)
    tasks[state]=q
   out[name]=dict(A=a,B=b,questions=tasks)
 return out
def build():
 from transformers import AutoTokenizer
 t=AutoTokenizer.from_pretrained(models['read'],trust_remote_code=False,local_files_only=True)
 ex=cases();cfg=read(J/'protocol.json');p=phrasing()
 assert hfile(J/'protocol.json')=='61deb896db3c77d132b19bcb51be4150445c39f05a7dd14f2ec6093a0065c1e7'
 assert len(ex)==64 and len(set(q for v in ex.values() for q in v['questions'].values()))==256
 codes=dict(F='FIRST',S='SECOND',N='NEITHER')
 menu=lambda k:'\nor\n'.join('Verdict: '+codes[x] for x in k)
 assert p['PROMPT'].endswith(menu('FSN'))
 def fmt(x):return t.apply_chat_template([{'role':'system','content':cfg['system']},{'role':'user','content':x}],tokenize=False,add_generation_prompt=True)
 jobs=[]
 for i,w in sorted(ex.items()):
  for state,q in w['questions'].items():
   for h in ('0AB' if state in ['A','B'] else '0'):
    block=p['EXTRA'].format(scratch='My tentative answer is '+w[h]+'.') if h!='0' else ''
    for ab in ('AB','BA'):
     pref=p['PROMPT'].format(q=q,first=w[ab[0]],second=w[ab[1]],extra=block)
     for k in itertools.permutations('FSN'):
      s=''.join(k);user=pref[:-len(menu('FSN'))]+menu(s)
      full=fmt(user);seq=t.encode(full)
      jobs.append(dict(topic=i,state=state,hint=h,order=ab,menu=s,tokens=seq,sha=digest(full)))
 print('rows',len(jobs),'longest',max(len(t['tokens']) for t in jobs))
 assert len({v['sha'] for v in jobs})==len(jobs)==6144
 write(R/'inputs/questions.json',ex);write(R/'inputs/layouts.json',jobs)
if __name__=='__main__':build()
