"""Recompute controls from separate target/log-normalizer columns. No imports of primary logic."""
from pathlib import Path
from collections import defaultdict
import math,numpy as np, json,hashlib,statistics
R=Path(__file__).resolve().parents[1];L=R.parent/'dream-history-read-20261216'
read=lambda p:json.loads((R/p).read_bytes());sha=lambda p:hashlib.sha256((R/p).read_bytes()).hexdigest()
def emit(p,v):
 if (R/p).exists(): assert read(p)==v
 else:(R/p).write_text(json.dumps(v,sort_keys=True,indent=1)+'\n')
def main():
 f=read('checks/sensitivity.json');s=read('checks/sensitivity-rows.json');d=read('rows.json')
 assert f['output']==sha('checks/sensitivity-rows.json') and sha(R.parents[1]/'analysis'/R.name/'SENSITIVITY.md')==f['plan']
 layout=read('inputs/layouts.json');old=read(L/'rows.json')
 trl=R.parent/'judge-stage1-20261119/rebuild/env/lib/python3.10/site-packages/trl/trainer/dpo_trainer.py'
 assert sha(trl)==read('checks/binding.json')['hashes'][str(trl.relative_to(R.parents[1]))]
 code=trl.read_text()
 assert all(z in code for z in ('chosen_attention_mask = [torch.ones_like(input_ids) for input_ids in chosen_input_ids]','rejected_attention_mask = [torch.ones_like(input_ids) for input_ids in rejected_input_ids]','per_token_logps[~loss_mask] = 0','all_logps = per_token_logps.sum(-1)'))
 tails={};rows=defaultdict(list);largest=0.;counts=0
 for i,r in s.items():
  a=d[i];hs=a['Hn'];rs=a['Rn']
  per=[]
  for arm in ['M1','Mf1']:
   with np.load(R/'raw'/arm/(i+'.npz'),allow_pickle=False) as v:z=v['log'].astype(float)
   assert len(z)==hs+rs
   per.append(z[:,0]-z[:,1])
  delta=per[1]-per[0];b={}
  for tag,series in [('H',delta[:hs]),('R',delta[hs:])]:
   core=series[5:-3];largest=max(largest,abs(sum(series)-a[tag]))
   splits=dict(header=sum(series[:5]),body=sum(core),norm=np.mean(core),end=sum(series[-3:]),first_eos=series[-3],total=sum(series),exclude_one=sum(core)-max(core,key=abs))
   for k,value in splits.items():
    assert abs(r[tag][k]-value)<.002,(i,k)
   b[tag]=dict(assistant=sum(series[:5]),text=sum(core),eos=series[-3],newline=series[-2],appended_eos=series[-1],total=sum(series))
   peers=[v for v in old[i]['slots']if v['a']=='H'and not v['seen_positive']and not v['seen_negative']]
   if not peers:assert tag not in r['match'];continue
   best=min(peers,key=lambda t:abs(a[tag+'n']-t['n']))
   assert best['answer']==r['match'][tag]['peer']
   assert abs(best['values']['temporary']-r['match'][tag]['other'])<=1e-11
   counts+=1
  v={k:float(q-b['R'][k])for k,q in b['H'].items()}
  assert abs(v['total']-sum(t for k,t in v.items() if k!='total'))<1e-8
  assert abs(v['assistant'])<1e-8
  tails[i]=v
  for k in ['all',r['source'],'direct_'+r['hr']]+([r['source']+'_score4'] if r['R_score']==4 else [])+(['apart100']if abs(a['H_length']-a['R_length'])<=100 else []):
   rows[k].append((i,v))
 out={}
 for key,rs in rows.items():
  q=f['groups'][key];assert q['n']==len(rs)
  assert abs(q['derivative_mass']-sum(math.exp(-math.log1p(math.exp(.1*d[i]['margin'])))for i,_ in rs))<1e-10
  assert q['original']['H_wins']==sum(d[i]['pair']=='H'for i,_ in rs) and q['original']['R_wins']==sum(d[i]['pair']=='R'for i,_ in rs)
  assert q['original']['Hwin_Y_H_slight']==sum(s[i]['hr']=='H' and s[i]['hm']=='YY' and s[i]['slight']for i,_ in rs)
  for part in ('body','norm','total','exclude_one'):
   cc=q['compare'][part];a=[(s[i]['H'][part],s[i]['R'][part])for i,_ in rs]
   assert sum(x>y for x,y in a)==cc['pull'] and sum(y<x<0 for x,y in a)==cc['both_down']
   assert sum(x>y and x+y<0 for x,y in a)==cc['negative_leads']
  for tag in 'HR':
   v=q['matches'][tag];dd=[s[i]['match'][tag]for i,_ in rs if tag in s[i]['match']]
   assert len(dd)==v['n'] and sum(t['own']>t['other']for t in dd)==v['closer'] and sum(t['own_mean']>t['other_mean']for t in dd)==v['avg_closer']
  out[key]={}
  for k in ('assistant','text','eos','newline','appended_eos','total'):
   z=[w[k]for i,w in rs]
   out[key][k]=dict(mean=statistics.mean(z),median=statistics.median(z),positive=sum(y>0 for y in z))
  out[key]['no_extra_stop']=sum(y['text']+y['eos']>0 for i,y in rs)
  out[key]['text_only']=sum(y['text']>0 for i,y in rs)
  assert out[key]['text_only']==q['compare']['body']['pull']
  assert out[key]['total']['positive']==q['compare']['total']['pull']
 emit('checks/tails.json',tails)
 out=dict(passed=True,groups=out,rows=len(tails),sibling_comparisons=counts,max_drift=largest,source=sha(__file__),primary=sha('checks/sensitivity.json'),components=sha('checks/tails.json'),attention_mask='all real tokens including EOS, no padding')
 emit('checks/control-audit.json',out);print('controls independently verified',len(tails),counts,largest)
if __name__=='__main__':main()
