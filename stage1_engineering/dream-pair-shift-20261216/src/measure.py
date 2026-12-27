from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from stats import *
def main():
 p=protocol();bindings=read(R/'inputs/mapping.json');readout={}
 for arm in A:
  assert hfile(receipt(arm))==read(R/'checks/read-seal.json')[arm]
  d=read(receipt(arm));assert d['n']==139 and d['protocol']==hfile(R/'protocol.json')
  assert all(d['controls'][name]for name in ('future_not_visible','repeat','position_shift_detected'))
  readout[arm]={r['id']:r['answers'] for r in d['rows']}
 scores={}
 for i,b in bindings.items():
  v=dict(b)
  for j,k in enumerate(['H','R']):
   lo,hi=[readout[a][i][j]for a in A]
   assert b[k]==lo['answer']==hi['answer'] and b[k+'n']==lo['n']==hi['n']
   v[k+'_hash']=b[k];v[k]=hi['logp']-lo['logp']
  v['margin']=v['H']-v['R'];v['classification']=classify(v['H'],v['R'])
  scores[i]=v
 write(R/'shifts.json',scores)
 write(R/'checks/shift-locked.json',dict(shifts=hfile(R/'shifts.json'),raw=hfile(R/'checks/read-seal.json')))
 refs=read(L/'rows.json');votes=read(O/'rows.json')
 for i,v in scores.items():
  prior=refs[i];signal=next(k for k in prior['slots']if k['answer']==v['H_hash'])
  assert signal['n']==v['Hn'] and signal['L']==v['H_length'] and signal['seen_positive']
  v['old_H']=signal['values']['temporary']
  d=votes[i]['counts']['HR'];v['pair']='H'if d['win']else 'R' if d['loss'] else 'other'
  v['hm']=votes[i]['votes']['H'];v['rm']=votes[i]['votes']['R'];v['against_clear']=bool(d['clear_loss'])
 groups=summaries(scores)
 a=groups['all'];route=a['outcome']
 write(R/'rows.json',scores)
 s=dict(route=route,protocol=hfile(R/'protocol.json'),rows=hfile(R/'rows.json'),sealed=hfile(R/'checks/shift-locked.json'),groups=groups,initial_loss=math.log(2),gpu_seconds=read(R/'resource-ledger.json')['seconds'],new_text=0,api=0,training=0)
 write(R/'summary.json',s);print(route,a['base'],a['shape'],a['drop_tail'])
if __name__=='__main__':main()
