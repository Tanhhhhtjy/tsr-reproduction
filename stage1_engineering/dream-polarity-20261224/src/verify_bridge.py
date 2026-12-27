"""Use only the archived arrays, source questions and the independently built index. No model execution."""
from pathlib import Path
import os,sys,json,math,struct,hashlib,collections,itertools,statistics,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
env()
from tokenizers import Tokenizer
import numpy as np
def verify():
 protocol();check_assets()
 olddir=E/'dream-query-20261222'
 check=read('checks/bridge.json')
 for k,h in check['archive'].items():assert sha(P/k)==h
 assert check['src']==sha(R/'src/bridge.py')
 tok=Tokenizer.from_file(str(M/'tokenizer.json'))
 qs=old(X,'inputs/questions.json');other=old(X,'rows.json')
 qjobs=json.loads((olddir/'inputs/sequences.json').read_bytes())
 flips=json.loads((olddir/'inputs/flips.json').read_bytes())
 assert set(flips)==set(qs)==set(check['rows'])and len(flips)==64
 families=collections.defaultdict(collections.Counter)
 tops=collections.defaultdict(collections.Counter);hinge=collections.defaultdict(list)
 ties=collections.Counter()
 errors=[];seen=set()
 for name,stim in qs.items():
  fam=name.split('-')[0]
  hits=[];menu=[];own=[];positions=[]
  for state in 'AB':
   row=check['rows'][name][state]
   uid=row['uid']
   assert str((olddir/'raw'/(uid+'.npz')).relative_to(P))in check['archive']
   assert uid==flips[name][state]['A']['full']['uid']and uid not in seen
   seen.add(uid)
   p=qjobs[uid]
   q=stim['questions'][state]
   assert tok.decode(p['ids'],skip_special_tokens=False).endswith('<|user|>\n'+q+'<|end_of_text|>\n<|assistant|>\n')
   assert p['n0']==len(p['ids'])==row['positions'] and [i+1 for i,_ in enumerate(p['pos'])]==[i+1 for i in p['pos']]
   with np.load(olddir/'raw'/(uid+'.npz'),allow_pickle=False)as f:
    w=f['mid']
    # Convert BF16 with exponent/sign masks, not torch or an FP32 bit cast.
    z=w.astype('int32')
    expo=z//128%256
    assert expo.max()<255
    full=np.ldexp(np.where(expo==0,0.,1.)+(z%128)/128,np.maximum(expo,1)-127)*np.where(z>=32768,-1.,1.)
    assert full.max()==f['log'][0,0,3]
   assert full.argmax()==row['top']
   maxset=np.where(full==full.max())[0].tolist()
   answer=tok.decode([row['top']],skip_special_tokens=False).strip()
   cmd,*lines=q.splitlines()
   if fam=='qualify':
    valid=[line.split()[1]for line in lines if int(line.split()[3])>=int(cmd.split()[2])]
   elif fam=='update':valid=[s.split('current code ')[1][:-1]for s in lines]
   elif fam=='remain':valid=[str(int(l.split()[2])-int(l.split()[6][:-1]))for l in lines]
   else:valid=[str(sum(map(int,l.split('+'))))for l in lines]
   assert list(map(lambda i:tok.decode([i]),row['solution_ids']))==valid
   peak=float(full.max())
   probabilities=[math.exp(float(v)-peak)for v in full]
   normalizer=math.fsum(probabilities)
   mass=math.fsum(probabilities[j]for j in row['solution_ids'])/normalizer
   errors.append(abs(mass-row['mass_both']))
   cls='tied'if len(maxset)>1 else ('correct' if answer in valid else 'wrong_value'if re.fullmatch('[A-Za-z]'if fam in ('qualify','update')else '[0-9]+',answer)else 'other')
   assert row['first_type']==cls
   if len(maxset)>1:
    ties['n']+=1
    ties['any_legal']+=int(any(tok.decode([i]).strip()in valid for i in maxset))
   assert bool(row['hit'])==(cls=='correct')
   if cls=='correct':assert valid[row['first_index']]==answer
   hits.append(cls=='correct');positions.append(row['first_index'])
   own.append(row['first_index']==row['relevant_index'])
   nominal=sum(other[name][state+'0']['raw'])
   menu.append(nominal>0 if state=='A'else nominal<0)
   assert menu[-1]==row['menu_right']
   for key in (fam,'all','math'if fam in ('add','remain')else'rule'):
    families[key].update({cls:1});hinge[key].append(mass)
    tops[key].update({'TIE' if len(maxset)>1 else answer:1})
  for key in (fam,'all','math'if fam in ('add','remain')else'rule'):
   families[key]['approved_both']+=int(all(hits))
   families[key]['relative_both']+=int(all(menu))
   families[key]['two_relevant_records']+=int(all(own))
   families[key]['position0']+=positions.count(0)
 for key,stats in families.items():
  target=check['stats'][key]
  for k in ['correct','tied','wrong_value','other']:assert stats[k]==target['first_types'].get(k,0)
  assert (stats['approved_both'],stats['relative_both'],stats['two_relevant_records'],stats['position0'])==(target['both_legal'],target['pair_both'],target['both_relevant'],target['top_first_record'])
  errors.append(abs(statistics.median(hinge[key])-target['mass_median']))
 assert max(errors)<1e-12
 print(save('checks/bridge-verification.json',dict(ok=True,full_rows=len(seen),ties=ties,tops=tops,counters=families,max_mass_difference=max(errors),readback=sha(R/'checks/bridge.json'),source=sha(Path(__file__)))),tops['all'],ties)
if __name__=='__main__':verify()
