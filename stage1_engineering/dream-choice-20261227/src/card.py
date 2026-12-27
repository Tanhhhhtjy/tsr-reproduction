"""Generate a data-minimised offline view only after both numerical and decision checks."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
MODES=['B','H','native','similarity']
ROLE='BHR'
REL=['BH','HR','BR']
LABEL={'STOP_INSTRUMENT':'三份稿均可读的题数不足，以下只用于检查读数。',
 'DIRECTION_SUPPORTED_REVIEW_ONLY':'两项配对要求同时满足，只能作为开发结果。',
 'NO_JOINT_SUPPORT':'两项配对要求未同时满足，保留原选择。'}
def link(p,file,slot):
 z=read(file);assert z[slot]==sha(R/p)
 return read(p)
def export():
 protocol()
 assert read('checks/independent.json')['verified']
 assert read('checks/independent-sensitivity.json')['verified']
 r=link('checks/result.json','checks/independent.json','result_check')
 rows=link('checks/rows.json','checks/result.json','rows')
 m=link('checks/measures.json','checks/result.json','tables')
 raw=link('checks/readouts.json','checks/score-seal.json','values')
 limits=link('checks/sensitivity.json','checks/independent-sensitivity.json','result')['usefulness']
 assert len(rows)==139 and len(raw)==417
 def compact(i):
  x=rows[i]
  out=dict(o=int(x['origin'][-1]), l=[x['length'][j]for j in ROLE],v=''.join(x['win'][j] for j in REL),
    y=''.join(x['grade'][j]for j in ROLE),d=[])
  assert set(out['y'])<=set('YNU')and set(out['v'])<=set('BHR?')and out['o'] in (0,1)
  for k in ROLE:
   z=raw[x['key'][k]]
   out['d'].append([z['s'],z['w']] if z['valid']else None)
  return out
 data=[compact(i)for i in sorted(rows,key=lambda i:digest('view/r1|'+rows[i]['key']['R']))]
 assert len({canon(x)for x in data})==len(data)
 a=m['choice']['all']
 overview=[]
 for key in MODES:
  z=a['arms'][key]
  y=limits[key]['ledger']
  assert z['pair']['exemplar_Y_rejected_N_and_wins']==y['supported']['number']
  overview.append([z['correct'],z['accepted']['Y'],y['supported']['number'],y['loses_R']['number'],y['opposite']['number']])
 c=lambda k:a['paired']['similarity'][k]['strict']
 pp=[{kk:c(k)[kk] for kk in ('gained','lost','p','net')}for k in ('B','native')]
 ann=dict(data=data,summary=overview,contrast=pp,both=m['coverage']['BHR'],result=LABEL[r['result']])
 assert ann['both']==sum(None not in a['d']for a in data)
 return ann
def main():
 d=export()
 text0=(R/'src/card.html').read_text()
 assert text0.count('%%DATA%%')==1 and text0.count('%%CODE%%')==1
 obj=canon(d).decode();assert '<'not in obj and '>'not in obj
 t=text0.replace('%%DATA%%',obj).replace('%%CODE%%',(R/'src/card.js').read_text())
 p=R/'index.html'
 if p.exists():assert p.read_text()==t
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('x')as f:f.write(t)
 print('offline',sha(p),len(t.encode()),len(d['data']))
if __name__=='__main__': main()
