"""Only arithmetic on recorded values. Compare the actual training layout and the generator's stopping boundary."""
import sys,math,statistics as st,ast
import numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main():
 env=B/'env/lib/python3.10/site-packages';dpo=env/'trl/trainer/dpo_trainer.py';stop=env/'vllm/engine/output_processor/stop_checker.py';sp=env/'vllm/sampling_params.py'
 gen=s_sources['chat'];send=[z for z in ast.walk(ast.parse(gen.read_text())) if isinstance(z,ast.Call) and ast.unparse(z.func)=='SamplingParams']
 assert len(send)==1;params={k.arg:ast.unparse(k.value)for k in send[0].keywords}
 assert params['stop']=='self.tokenizer.eos_token' and 'ignore_eos' not in params
 assert 'seq.get_last_token_id() == seq.eos_token_id' in stop.read_text() and 'ignore_eos: bool = False' in sp.read_text()
 assert all((k+'_input_ids = '+k+'_input_ids + [tokenizer.eos_token_id]')in dpo.read_text() for k in ['chosen','rejected'])
 sources=[dpo,gen,stop,sp,Path(__file__)]
 for role in A:
  for p in ['config','generation_config','tokenizer_config']:
   f=M/role/(p+'.json');sources.append(f)
   cfg=read(f);assert (cfg['eos_token']=='<|end_of_text|>' and ' + eos_token' in cfg['chat_template'])if p.startswith('tokenizer')else cfg['eos_token_id']==128001
 d=read(R/'rows.json');lay=read(R/'inputs/layouts.json');prior=read(R/'checks/tails.json')
 groups={'all':[],'M0':[],'Mi':[],'H_wins':[],'R_wins':[],'other':[],'cap_and_clean':[]}
 out={}
 for i,r in d.items():
  for item in lay[i]['candidates']:assert [j for j,t in enumerate(item['suffix'])if t==128001]==[len(item['suffix'])-3,len(item['suffix'])-1]
  pp={}
  for role in A:
   with np.load(R/'raw'/role/(i+'.npz'),allow_pickle=False)as u:y=u['log'].astype(float)
   h=y[:r['Hn'],2];w=y[r['Hn']:,2]
   pp[role]=[math.fsum(h[:k])-math.fsum(w[:k])for k in [None,-1,-2,-3]]
  total,last_out,live,body=[v-w for v,w in zip(pp['Mf1'],pp['M1'])]
  appended=total-last_out;newline=last_out-live
  assert abs(total-r['margin'])<1e-10 and abs(prior[i]['appended_eos']-appended)<1e-4
  assert abs(body-prior[i]['text'])<.002 and abs(newline-prior[i]['newline'])<1e-4
  a=dict(total=total,no_append=last_out,live=live,body=body,extra=appended,line=newline,first_eos=live-body,delta_loss=math.log1p(math.exp(-live*.1))-math.log1p(math.exp(-total*.1)))
  out[i]=a
  for group in ['all',r['source'],r['pair']+'_wins'if r['pair']!='other'else 'other']:groups[group].append(a)
  if r['R_length']<=2500 and not r['early']and not r['prompt_cut']:groups['cap_and_clean'].append(a)
 def roll(xs):
  s={k:dict(mean=st.mean(a[k]for a in xs),median=st.median(a[k]for a in xs),positive=sum(a[k]>0 for a in xs),n=len(xs))for k in xs[0]}
  s.update(mean_extra_over_mean_margin=s['extra']['mean']/s['total']['mean'],after_eos_share=(s['extra']['mean']+s['line']['mean'])/s['total']['mean'],gain_only_due_poststop=sum(a['total']>0>=a['live']for a in xs),loss_due_poststop=sum(a['total']<=0<a['live']for a in xs),dominant_extra=sum(a['total']>0 and a['total']>2*a['live'] for a in xs),end_to_loss=sum(a['delta_loss']for a in xs),avg_live_loss=st.mean(math.log1p(math.exp(-a['live']*.1))for a in xs),avg_full_loss=st.mean(math.log1p(math.exp(-a['total']*.1))for a in xs))
  return s
 write(R/'checks/token-bounds.json',out)
 agg={g:roll(rs) for g,rs in groups.items()}
 assert math.isclose(agg['all']['avg_full_loss'],read(R/'summary.json')['groups']['all']['values']['loss']['mean'],abs_tol=1e-9)
 write(R/'checks/token-layout.json',dict(posthoc=True,all_units_twice=True,rows=len(d),groups=agg,parameters=params,sources={str(z.relative_to(P)):hfile(z)for z in sources},cases=hfile(R/'checks/token-bounds.json')))
 print(agg['all'])
if __name__=='__main__':main()
