"""Separate evidence on the positive slot from the fixed negative, with joint upper bounds."""
import sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main():
 assert hfile(R/'checks/bridge.sha256')=='494fe265e85fb814acd59affe26d069a54973d960838c8f8ecd10cc6845e47de'
 g=read(R/'rows.json');j=read(T/'rows.json');tids=set(g)&set(j)
 assert all(j[i]['panel']=='extension' and g[i]['common'] for i in tids)
 assert read(R/'checks/independent.json')['ok'] and read(T/'checks/independent.json')['passed']
 src={}; hashes={}
 for name in ('scratch','scratchF'):
  p=T/'raw'/(name+'.json')
  hashes[name]=hfile(p)
  assert hashes[name]==read(T/'checks/locked.json')['outputs'][name]
  src[name]={x['id']:x for x in read(p)['rows']}
 cells={};groups=collections.defaultdict(collections.Counter);stages=collections.defaultdict(collections.Counter)
 for i in sorted(tids,key=int):
  a=j[i];p=g[i]
  assert a['q']==read_cache[i]['q']
  rr=a['votes'].get('R')
  key={None:'missing','YY':'good_R','NN':'bad_R'}.get(rr,'uncertain_R')
  v={name:int(a['outcomes'][name]) for name in ('F','alwaysH','D','P')}
  allv=[r for k in 'HB' for r in p[k] if r['reason']=='eligible']
  seen={r['normalized'] for r in allv}
  v['either']=max(v['F'],v['alwaysH'])
  v['top']=int(any(s['score']==5 and s['votes']=='YY' for s in allv))
  v['any_slot']=int(any(s['votes']=='YY' for s in allv))
  v['any_new']=0
  if rr:
   for name,arm in [('scratch','M1'),('scratchF','Mf1')]:
    q=src[name][i];m=a['proposal'][arm]
    assert q['output_hash']==m['hash']==digest(q['text'])
    v['new_'+arm]=int(m['usable'] and m['legal'] and m['votes']=='YY' and digest(q['text'].strip()) not in seen)
   v['any_new']=max(v['new_M1'],v['new_Mf1'])
  assert max(v['D'],v['P'])<=v['either']<=v['top']<=v['any_slot']
  bucket=next((t for t in ['F','alwaysH','top','any_slot','any_new'] if v[t]),'unresolved')
  if rr is None:
   v.pop('any_new')
   if bucket=='unresolved':bucket='no_slot_scratch_NA'
  cells[i]=dict(negative=key,frontier=bucket,indicators=v)
  for group in ['all',key]+(['observable_R'] if rr else []):
   groups[group].update(v);groups[group]['n']+=1;stages[group][bucket]+=1
 for gr in groups:
  assert sum(stages[gr].values())==groups[gr]['n']
 for col in ('any_new','new_M1','new_Mf1'):groups['all'].pop(col,None)
 out=dict(common_n=len(tids),counts=groups,mutually_exclusive=stages,source=[hfile(T/'rows.json'),hfile(R/'rows.json')],program=hfile(Path(__file__)),diagnostic=True)
 write(R/'checks/bridge-by-topic.json',cells);out['checks']=hfile(R/'checks/bridge-by-topic.json')
 write(R/'checks/bridge.json',out);print(groups['all'],groups.get('bad_R'),stages.get('bad_R'))
if __name__=='__main__':
 read_cache=read(T/'checks/intake.json')
 main()
