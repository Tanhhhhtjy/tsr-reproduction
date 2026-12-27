"""Post-seal measurement. Open the answer maps only after all admitted control batches are sealed."""
import sys,pathlib,statistics as stats,itertools
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from metric import *
def read_sealed(s):
 result={};proof=read(f'checks/{s}-seal.json')
 assert proof['protocol']==sha(R/'protocol.json') and proof['layout']==sha(R/f'inputs/{s}.json')
 spec=read('inputs/definition.json')
 assert read(f'checks/{s}-witness.json')['ok']
 for k,ref in proof['files'].items():
  bind(R/k,ref);meta=read(k)
  assert meta['layout']==proof['layout']
  for uid,sig in meta['rows'].items():
   p=R/'raw'/s/(uid+'.npy')
   assert sha(p)==sig and uid not in result
   result[uid]=pair(np.load(p,allow_pickle=False),spec['codes'])
 assert set(result)==set(read('inputs/'+s+'.json')) and len(result)==proof['uid_count']
 return result
def quant(a):
 q=np.quantile(list(a),[0,.05,.25,.5,.75,.95,1])
 return dict(zip(['min','p05','q1','median','q3','p95','max'],map(float,q)))
def sides(r,good):
 assert set(r)==set(good)
 z={}
 for pol in ['all','correct','incorrect']:
  ids=[k for k in good if (pol=='all'or (pol=='correct')==good[k])]
  a=[r[k]for k in ids];b=[good[k]for k in ids]
  raw={}
  for which in ('pass_q','fail_q'):
   d=[t[which]for t in a];truth=[y==(which=='pass_q')for y in b]
   raw[which]=dict(yes=sum(t['first']=='Y'for t in d),no=sum(t['first']=='N'for t in d),eligible=sum(t['valid']for t in d),
      natural_correct=sum(t['valid']and t['first']==('Y'if y else 'N')for t,y in zip(d,truth)),
      log_correct=sum(t['valid']and t['L']*(1 if y else -1)>0 for t,y in zip(d,truth)),Z=quant(t['Z']for t in d),L=quant(t['L']for t in d))
  z[pol]=dict(format=basic({k:r[k]for k in ids}),raw=raw,common=quant(t['bias']for t in a),signal=quant(t['s']for t in a),absolute=quant(abs(t['s'])for t in a),
    correct=sum(t['call']==('P'if y else 'F')for t,y in zip(a,b)),sign_conflict=sum(t['pass_q']['L']*t['fail_q']['L']<0 for t in a),
    abs_bias_bigger=sum(abs(t['bias'])>abs(t['s'])for t in a))
 return z
def a_detail(r,z):
 u=read('private/A.json')
 oldrows={v['id']:v for v in old(C,'checks/instrument.json')['rows']}
 d=[]
 for row in z['details']:
  g,b=row['good'],row['bad']
  oldrank=oldrows[u[g]]['q_yes']<oldrows[u[b]]['q_yes']
  d.append(dict(**row,oldrank=oldrank,good_s=r[g]['s'],bad_s=r[b]['s'],good_call=r[g]['call'],bad_call=r[b]['call']))
 assert sum(t['oldrank']for t in d)==5
 return dict(ordered_now_only=sum(not t['oldrank']and t['ranked']for t in d),ordered_old_only=sum(t['oldrank']and not t['ranked']for t in d),rows=d)
def ceiling(lines):
 # Only upper limits, no cutoff selected. A successful per-source threshold lies in [max bad,min good).
 events=collections.Counter()
 for row in lines:
  if row['separable']:
   assert row['max_bad']<row['min_good']
   events[row['max_bad']]+=1;events[row['min_good']]-=1
 best=active=0
 for x in sorted(events):
  active+=events[x];best=max(active,best)
 assert active==0
 return best
def b_detail(r,z,m,oldread):
 d=[]
 for total in z['details']:
  src=total['id'];x=m[src];state={w:r[v]for w,v in x['uids'].items()}
  order=['A','both','none','B']
  values=[state[w]['s']for w in order];v,g,u,h=values
  def all4(which):
   t=[state[w][which]for w in order]
   return all(a['valid'] and a['L']*(1 if (j<2)==(which=='pass_q')else -1)>0 for j,a in enumerate(t))
  def sep(which):
   t=[state[w][which]for w in order]
   vals=[a['L']*(1 if which=='pass_q'else -1)for a in t]
   return all(a['valid']for a in t) and min(vals[:2])>max(vals[2:])
  rel=[v-u,g-h];irr=[v-g,u-h]
  a,b=oldread[src]['A'],oldread[src]['B']
  two=state['A']['call']=='P' and state['B']['call']=='F'
  row=dict(total,first=x['relevant_first'],s=values,relevant=rel,irrelevant=irr,nuisance_signed=stats.mean(irr),interaction=rel[0]-rel[1],
    abs_main=abs(stats.mean(rel)),relevant_abs_mean=stats.mean(map(abs,rel)),max_bad=max(u,h),min_good=min(v,g),separation_margin=min(v,g)-max(u,h),separable=bool(total['valid']and min(v,g)>max(u,h)),
    yes_pass=all4('pass_q'),yes_fail=all4('fail_q'),pass_order_separable=sep('pass_q'),fail_order_separable=sep('fail_q'),contrast_both=two,
    top_legal_both=a['hit']and b['hit'],menu_both=a['menu_right']and b['menu_right'],agreement_old_menu=sum((state[w]['call']==c)==oldread[src][w]['menu_right']for w,c in [('A','P'),('B','F')]),
    direct_contrast=int(total['valid']and v>h),positive_effect=bool(stats.mean(rel)>0),overlap_status=('all4' if total['all_correct']else 'offset_only_possible' if total['valid']and min(v,g)>max(u,h)else 'not_separable'if total['valid']else 'unreadable'))
  assert stats.mean(rel)==row['effect'] and stats.mean(map(abs,irr))==row['unrelated']
  assert not row['all_correct']or row['separable']
  d.append(row)
 def summarize(rows):
  modes=['pass_order_separable','fail_order_separable','separable','all_correct','yes_pass','yes_fail','menu_both','top_legal_both','contrast_both','direct_contrast','valid','positive_effect','both_up','relevant_up','relevant_flip','wrong_flip','nuisance','same','stronger','good','bad']
  agg={k:sum(x[k]for x in rows)for k in modes}
  agg['n']=len(rows)
  agg['offset_upper']=ceiling(rows)
  agg['menu_and_both']=sum(x['menu_both']and x['contrast_both']for x in rows)
  agg['menu_and_all4']=sum(x['menu_both']and x['all_correct']for x in rows)
  agg['pass_positive']=sum(x['pattern'].count('P')for x in rows)
  agg['fixed_P']=sum(x['pattern']=='PPPP'for x in rows)
  agg['fixed_F']=sum(x['pattern']=='FFFF'for x in rows)
  agg['patterns']=dict(collections.Counter(x['pattern']for x in rows))
  agg['outcomes']=dict(collections.Counter(x['overlap_status']for x in rows))
  agg['effect_means']={k:stats.mean(x[k]for x in rows)for k in ('effect','unrelated','nuisance_signed','abs_main','relevant_abs_mean','interaction')}
  agg['effect_medians']={k:stats.median(x[k]for x in rows)for k in ('effect','unrelated','nuisance_signed','abs_main','relevant_abs_mean','interaction','separation_margin')}
  return agg
 groups={'all':d}
 for nm,fams in [('arithmetic',('add','remain')),('rule',('update','qualify'))]+[(k,[k])for k in ('add','remain','update','qualify')]:
  groups[nm]=[x for x in d if x['id'].split('-')[0]in fams]
  for flag,cat in [(True,'first'),(False,'second')]:
   groups[nm+'-'+cat]=[x for x in groups[nm]if x['first']==flag]
 for pos in (True,False):groups['first'if pos else 'second']=[x for x in d if x['first']==pos]
 return dict(rows=d,order=order,by={k:summarize(v)for k,v in groups.items()})
def run():
 protocol()
 done=read('checks/controls-end.json')
 assert all(sha(R/f'checks/{s}-seal.json')==done['seals'][s]for s in done['finished'])
 assert done['finished']==('AB'if read('checks/format-only.json')['allow_B']else 'A')
 data={s:read_sealed(s)for s in done['finished']}
 struct0=read('checks/structure.json')
 dec={};m=struct0['B'];extra={}
 a=dec['A']=test_a(data['A'])
 assert a['allow_B']==('B'in data)
 extra['A']=a_detail(data['A'],a)
 health={'A':sides(data['A'],{uid:ok for uid,(g,ok)in struct0['A'].items()})}
 if 'B'in data:
  b=dec['B']=test_b(data['B'])
  health['B']=sides(data['B'],{uid:w in ('A','both')for v in m.values()for w,uid in v['uids'].items()})
  extra['B']=b_detail(data['B'],b,m,read('checks/bridge.json')['rows'])
 allow='B'in data and a['passed']and dec['B']['passed']
 gates=dict(allow_C=allow,panels=dec,route='C_ELIGIBLE'if allow else 'STOP_FORMAT_A' if not a['allow_B'] else 'STOP_FORMAT_B'if not dec['B']['requirements']['rows']else 'STOP_CONTROL_CONTENT',
       failures=['%s.%s'%(s,k)for s in dec for k,b in dec[s]['requirements'].items()if not b])
 save('checks/pairs.json',data);save('checks/detail.json',extra);save('checks/health.json',health)
 print('gate',save('checks/gate.json',gates),gates['route'],gates['failures'])
 for s,r in dec.items():print(s,r['format'],r['totals'],r['requirements'])
if __name__=='__main__':run()
