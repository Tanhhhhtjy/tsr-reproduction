"""Posthoc sensitivity on previously vetted answers. Historical blinded votes only."""
from pathlib import Path
import json,statistics as st,numpy as np,collections,math
root=Path(__file__).resolve().parents[1]
L=root.parent/'dream-history-read-20261216'
def read(f):return json.loads(f.read_bytes())
def dump(name,x):(root/'checks'/name).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=1)+'\n')
def probe(a):
 m=len(a)
 delta=sorted(r['after']-r['before'] for r in a)
 x=st.fmean(r['before']for r in a);y=st.fmean(r['after']for r in a)
 cut=m//10
 return dict(n=m,before=x,after=y,delta=y-x,median=st.median(delta),trim10=st.fmean(delta[cut:m-cut]),
 down=sum(d<0 for d in delta),up=sum(d>0 for d in delta),down_10pp=sum(d<-.1 for d in delta),up_10pp=sum(d>.1 for d in delta),down_50pp=sum(d<-.5 for d in delta),up_50pp=sum(d>.5 for d in delta),
 q=np.quantile(delta,[.1,.25,.5,.75,.9]).tolist(),half_to_low=sum(r['before']>=.5>r['after']for r in a),low_to_half=sum(r['after']>=.5>r['before']for r in a))
def tab(a):
 by=collections.defaultdict(list)
 for r in a:by[r['j']].append(r)
 q=probe([{m:st.fmean(t[m]for t in v)for m in ['before','after']}for v in by.values()])
 return dict(rows=probe(a),prompt_average=q)
def go():
 prior=read(root/'checks/endpoint-rows.json');large=read(L/'rows.json');ids=read(L/'inputs/layouts.json')
 allp=[]; skip=0
 for s in prior:
  i=s['archive_id']
  z=large[i]; lay=ids[i]['candidates']
  meta={}
  for mm in ['M1','Mf1']:
   with np.load(L/'raw'/mm/(i+'.npz'),allow_pickle=False) as a:meta[mm]=a['log']
  pos=0;by={}
  for j,u in enumerate(lay):
   n=len(u['suffix']);pos+=n
   if u['answer']not in by:by[u['answer']]=(u['suffix'],j,pos-3)
  seen=set()
  for v in z['slots']:
   if v['seen_positive'] or v['seen_negative']or (v['a'],v['answer'])in seen:continue
   seen.add((v['a'],v['answer']))
   suffix,j,k=by[v['answer']]
   if suffix[-3:]!=[128001,198,128001] or 128001 in suffix[:-3]:
    skip+=1;continue
   assert len(suffix)==v['n']
   b,h=[float(np.exp(meta[m][k,2].astype('float64'))) for m in ['M1','Mf1']]
   allp.append(dict(j=s['j'],arm=v['a'],mark=v['mark'],candidate=j,chars=v['L'],t=v['n'],before=b,after=h))
 panels={}
 for name in ['H','B']:
  z=[v for v in allp if v['arm']==name]
  panels[name]=tab(z)
  for k in ['YY','NN']:panels[name+'_'+k]=tab([v for v in z if v['mark']==k])
 other={k:probe([t[k]for t in prior if k in t])for k in ['H','R','peer']}
 cutall=read(root/'checks/pairs.json');answers={}
 for name,p in [('all',lambda t:True),('R_ge_100',lambda t:t['r']>=100),('R_lt_100',lambda t:t['r']<100),('both_ge_100',lambda t:min(t['h'],t['r'])>=100),('gap_gt1',lambda t:t['gap']>1),('gap1',lambda t:t['gap']==1),('R_from_past',lambda t:t['s']=='M0'),('R_from_current',lambda t:t['s']=='Mi')]:
  rows=[t for t in cutall if p(t)]
  answers[name]=dict(n=len(rows),long=sum(t['d']>0 for t in rows),d=st.fmean(t['d']for t in rows),frac_total_gap=sum(t['d']for t in rows)/sum(t['d']for t in cutall),hmean=st.fmean(t['h'] for t in rows),rmean=st.fmean(t['r']for t in rows),from_past=sum(t['s']=='M0'for t in rows),r_under100=sum(t['r']<100 for t in rows))
 x=dict(panels=panels,excluded_layouts=skip,original=other,train=answers)
 dump('others.json',allp);dump('robust.json',x)
 for k,v in panels.items():
  a=v['prompt_average']
  print(k,v['rows']['n'],a['n'],[round(a[m],4)for m in ['before','after','delta','median','trim10']],a['down'])
 for k,v in other.items():print(k,[round(v[m],4) for m in ['down_10pp','up_10pp','trim10','down_50pp','up_50pp','half_to_low','low_to_half']])
 print('skip',skip)
 for k,v in answers.items():print(k,v['n'],v['long'],round(v['d'],1),round(v['frac_total_gap'],4),v['from_past'],v['r_under100'])
if __name__=='__main__':go()
