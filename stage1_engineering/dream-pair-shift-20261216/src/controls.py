"""Post-hoc anatomical decomposition. No new inference, rerouting or re-ranking."""
from pathlib import Path
from collections import Counter
import sys,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
import statistics as st, math
def anatomy(i,ids):
 tt={}
 for m in A:
  rec=np.load(R/'raw'/m/(i+'.npz'),allow_pickle=False)
  tt[m]=rec['log'][:,2].astype(np.float64)
 z=tt['Mf1']-tt['M1'];out=[]
 begin=0
 for r in ids:
  a=r['suffix'];b=z[begin:begin+len(a)];begin+=len(a)
  assert a[:5]==[27,91,78191,91,397] and a[-3:]==[128001,198,128001]
  c=b[5:-3];assert len(c)>0
  out.append(dict(header=float(b[:5].sum()),end=float(b[-3:].sum()),first_eos=float(b[-3]),body=float(c.sum()),norm=float(c.mean()),total=float(b.sum()),exclude_one=float(c.sum()-c[np.argmax(abs(c))])))
 assert begin==len(z)
 return out
def tab(d):
 n=len(d)
 if not n:return dict(n=0)
 tally=Counter();compare={}
 for m in ['body','norm','exclude_one','total','header','end','first_eos']:
  h=[r['H'][m] for r in d];rr=[r['R'][m]for r in d]
  compare[m]=dict(H_mean=st.mean(h),R_mean=st.mean(rr),H_median=st.median(h),R_median=st.median(rr),D_mean=st.mean(h)-st.mean(rr),pull=sum(a>b for a,b in zip(h,rr)),negative_leads=sum(a>b and -b>a for a,b in zip(h,rr)),both_down=sum(0>a>b for a,b in zip(h,rr)),H_up=sum(a>0 for a in h),R_down=sum(b<0 for b in rr))
 for r in d:
  tally.update(dict(H_wins=r['hr']=='H',R_wins=r['hr']=='R',R_yy=r['rm']=='YY',H_yy=r['hm']=='YY',Rwin_NN_H=r['hm']=='NN' and r['hr']=='R',Rwin_YY_R=r['rm']=='YY' and r['hr']=='R',Hwin_Y_H=r['hm']=='YY' and r['hr']=='H',Hwin_NN_H=r['hm']=='NN'and r['hr']=='H',Hwin_Y_H_slight=r['hm']=='YY'and r['slight'],single_R_bad=r['rm']=='NN',much_easier=r['D']>0 and r['margin_ok']))
 matched={}
 for k in 'HR':
  t=[r['match'][k]for r in d if k in r['match']]
  if not t:continue
  matched[k]=dict(n=len(t),anchor_down=sum(x['own']<0 for x in t),sibling_down=sum(x['other']<0 for x in t),closer=sum(x['own']>x['other']for x in t),avg_closer=sum(x['own_mean']>x['other_mean']for x in t),median_anchor_vs_peer=st.median(x['own']-x['other']for x in t),median_avg=st.median(x['own_mean']-x['other_mean']for x in t),median_tok=st.median(x['distance']for x in t),all_check=st.mean(x['prob']for x in t),mean_peer=st.mean(x['other']for x in t))
 return dict(n=n,compare=compare,matches=matched,original=tally,derivative_mass=sum(r['deriv']for r in d),derivative_mean=st.mean(r['deriv']for r in d),derivative_med=st.median(r['deriv']for r in d))
def go():
 assert read(R/'checks/independent.json')['passed']
 data=read(R/'rows.json');layout=read(R/'inputs/layouts.json');large=read(L/'rows.json')
 intake=read(J/'checks/intake.json');pair=read(O/'rows.json')
 detail={};bound=max(abs(x['H']-x['old_H'])for x in data.values())
 for i,r in data.items():
  h,neg=anatomy(i,layout[i]['candidates'])
  assert math.isclose(r['H'],h['total'],abs_tol=1e-10) and math.isclose(r['R'],neg['total'],abs_tol=1e-10)
  m=r['margin'];agreed=pair[i]['counts']['HR']['slight']
  t=detail[i]=dict(H=h,R=neg,D=m,R_score=int(intake[i]['scores']['R']),source=r['source'],hr=r['pair'],slight=agreed,rm=r['rm'],hm=r['hm'],match={},deriv=1/(1+math.exp(.1*m)),margin_ok=m>2*bound,shape_robust_negative=m>2*bound and -r['R']-r['H']>2*bound)
  other={}
  for v in large[i]['slots']:
   if v['a']=='H' and not v['seen_positive'] and not v['seen_negative']:
    assert v['answer'] not in (r['H_hash'],r['R_hash'])
    other.setdefault(v['answer'],v)
  if other:
   for who in 'HR':
    own=r['old_H'] if who=='H'else r['R'];n=r[who+'n']
    s=min(other.values(),key=lambda z:(abs(n-z['n']),z['slot']))
    y=s['values']['temporary'];p=st.mean(float(own>v['values']['temporary'])+.5*(own==v['values']['temporary']) for v in other.values())
    t['match'][who]=dict(own=own,other=y,own_mean=own/n,other_mean=y/s['n'],distance=abs(s['n']-n),prob=p,peer=s['answer'])
 a=list(detail.values())
 groups={'all':a}
 for k in ['M0','Mi']:
  z=[r for r in a if r['source']==k];groups[k]=z
  groups[k+'_score4']=[r for r in z if r['R_score']==4]
 for k in ['H','R','other']:groups['direct_'+k]=[r for r in a if r['hr']==k]
 groups['apart100']=[detail[i]for i,v in data.items()if abs(v['H_length']-v['R_length'])<=100]
 write(R/'checks/sensitivity-rows.json',detail)
 out=dict(posthoc=True,max_H_shape_change=bound,strict_perturbation_both_count=sum(x['shape_robust_negative']for x in a),groups={k:tab(q)for k,q in groups.items()},plan=hfile(P/'analysis'/R.name/'SENSITIVITY.md'),output=hfile(R/'checks/sensitivity-rows.json'))
 write(R/'checks/sensitivity.json',out);print('controls',out['strict_perturbation_both_count'],out['groups']['all']['matches'])
if __name__=='__main__':go()
