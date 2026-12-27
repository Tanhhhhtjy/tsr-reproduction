"""Leave only text and first EOS. Keep original trainer score alongside both counterfactual readout masks."""
import sys,statistics as st,numpy as np,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main():
 r=read(R/'rows.json');t=read(R/'checks/token-bounds.json');v=read(R/'checks/sensitivity-rows.json')
 rec=read(R/'checks/token-layout.json')['groups']
 raw={};extra={}
 for i,z in r.items():
  g=v[i]
  h,f=[math.fsum([g[s]['body'],g[s]['first_eos']]) for s in ['H','R']]
  assert abs(h-f-t[i]['live'])<1e-9
  raw[i]=dict(H=h,R=f,D=h-f)
  extra[i]=dict(x=z['margin']-(h-f),anchored_margin=z['margin'],shape=z['old_H']-z['H'])
 def roll(ks):
  h=[raw[i]['H']for i in ks];f=[raw[i]['R']for i in ks]
  return dict(n=len(ks),H_mean=st.mean(h),R_mean=st.mean(f),H_med=st.median(h),R_med=st.median(f),H_up=sum(x>0 for x in h),R_down=sum(x<0 for x in f),gain=sum(a>b for a,b in zip(h,f)),both_down_gain=sum(0>a>b for a,b in zip(h,f)),R_larger=sum(a>b and a+b<0 for a,b in zip(h,f)),one_side_own=sum(b<0 and a<0 for a,b in zip(h,f)))
 groups={'all':list(r),'H_wins':[i for i,z in r.items()if z['pair']=='H'],'R_wins':[i for i,z in r.items()if z['pair']=='R'],'other':[i for i,z in r.items()if z['pair']=='other'],'M0':[i for i,z in r.items()if z['source']=='M0'],'Mi':[i for i,z in r.items()if z['source']=='Mi'],'cap_and_clean':[i for i,z in r.items()if not z['prompt_cut'] and not z['early'] and z['R_length']<=2500]}
 for k,ids in groups.items():
  z=rec[k];a=roll(ids);assert a['gain']==z['live']['positive']
  assert abs(z['live']['mean']-(a['H_mean']-a['R_mean']))<1e-10
  assert z['gain_only_due_poststop']==sum(raw[i]['D']<=0<r[i]['margin'] for i in ids)
  assert z['dominant_extra']==sum(extra[i]['x']>raw[i]['D'] and r[i]['margin']>0 for i in ids)
  assert math.isclose(z['after_eos_share'],sum(extra[i]['x'] for i in ids)/sum(r[i]['margin']for i in ids),abs_tol=1e-12)
  assert abs(z['avg_live_loss']-np.mean([-math.log(1/(1+math.exp(-.1*raw[i]['D'])))for i in ids]))<1e-10
 write(R/'checks/visible-rows.json',raw)
 blob=dict(verified=True,roles={k:roll(z) for k,z in groups.items()},program=hfile(__file__),linked=hfile(R/'checks/visible-rows.json'))
 write(R/'checks/visible.json',blob)
 print('visible part',blob['roles']['all'])
if __name__=='__main__':main()
