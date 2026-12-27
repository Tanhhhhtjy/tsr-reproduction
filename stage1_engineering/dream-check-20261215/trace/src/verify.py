from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src'))
from check_raw import *
tr=R/'trace';d=rd(tr/'protocol.json')
s=rd(tr/'summary.json');r=rd(tr/'rows.json');primary=rd('rows.json');f=rd('inputs/frame.json')
def texts(p):
 return {(x['id'],x['slot']):x['text'] for x in rd(p)['rows']}
notes=texts('raw/notes.json');o=texts('raw/answers.json');z={**o,**texts('cap/raw/answers.json')}
bytext={}
for (i,a),v in notes.items():
 if not primary[i]['archive_good']:
  item='REQUEST:\n'+f[i]['q']+'\n\nCANDIDATE:\n'+f[i]['draft']+'\n\nPROPOSED TEST:\n'+v
  assert item not in bytext;bytext[item]=(i,a)
assert len(bytext)==76
marks=collections.defaultdict(list);ret=dict(x.split() for x in (tr/'logs/returns.txt').read_text().splitlines() if x.strip())
for panel in d['panels']:
 ids=set()
 for name in panel:
  p=tr/'review'/name;vote=rd(p/'votes.json')
  assert pin(p/'votes.json')==ret[name] and pin(p/'packet.json')==d['packets'][name]['sha256']
  block=set()
  for x in rd(p/'packet.json'):
   i,a=bytext[x['prompt']]
   code=vote[x['id']][0];u=o[i,a];v=z[i,a]
   seq=lambda p,q:'ANSWER X:\n'+p+'\n\nANSWER Y:\n'+q
   assert i not in block and i+a not in ids
   block.add(i);ids.add(i+a)
   if seq(u,v)!=x['answer']:
    assert seq(v,u)==x['answer']
    if len(code)==3:code=code[0]+code[2]+code[1]
   if u==v and len(code)==3:assert code[1]==code[2]
   marks[i+a].append(code)
 assert len(ids)==76
assert sum(len(u) for u in marks.values())==152
assert set(s['excluded'])=={j[:-1] for j,c in marks.items() if 'S' in c}
assert set(r)=={j for j in marks if j[:-1] not in s['excluded']}
for j,t in r.items():
 i,a=j[:-1],j[-1];assert t['blind']==marks[j] and t['first_check']==primary[i][a]['check']
 assert t['matched']==(rd('rows.json')[i]['Q']['fallback'] and rd('rows.json')[i]['H']['fallback'])
 assert t['answer_ok']==primary[i][a]['supplement']['approved']
for kind,info in s['tables'].items():
 for label,stat in info.items():
  how=kind[0];pick=kind[1:]
  js=[j for j in r if primary[j[:-1]][j[-1]]['check']==how*2 and (pick=='both' or pick==j[-1]) and (label=='all' or r[j]['matched'])]
  assert len(js)==stat['n']
  rec={}
  for j in js:
   codes=marks[j]
   if all(b.startswith(how) for b in codes):
    rec[j]=''.join(next(iter(c)) if len(c)==1 else '?' for c in [set(b[ix] for b in codes) for ix in [1,2]])
  assert stat['confirmed']==len(rec) and collections.Counter(rec.values())==stat['sides']
  for text,digit in [('absent','0'),('present','1'),('unclear','?')]:
   chosen={j for j,c in rec.items() if c[1]==digit}
   assert stat[text]==len(chosen) and stat[text+'_and_final_pass']==sum(r[j]['answer_ok'] for j in chosen)
assert s['source']==pin(tr/'rows.json') and s['original_summary']==pin('summary.json')
doc=dict(votes=152,inputs=76,by_text=True,verified=True,protocol=pin(tr/'protocol.json'),summary=pin(tr/'summary.json'),code=pin('trace/src/verify.py'))
save(tr/'checks/verified.json',doc);print(doc)
