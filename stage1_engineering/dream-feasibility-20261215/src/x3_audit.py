"""Read only already reported, label-free-of-text X3 numbers. Neither renderer nor inference imported."""
from pathlib import Path
import statistics as st,random,json,math,hashlib,collections
R=Path(__file__).resolve().parents[1]; P=R.parents[1];D=P/'tsr-diag-20261109/out'
def get(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stats(a):
 if not a:return None
 rng=random.Random(20261109);m=len(a)
 s=sorted(sum(a[rng.randrange(m)] for _ in a)/m for j in range(1000))
 return dict(n=m,mean=st.mean(a),ci95=[s[25],s[974]])
def calc(rows):
 if not rows:return None
 return dict(n=len(rows),seven_vs_seven=stats([x['a'] for x in rows]),filtered=stats([x['b'] for x in rows]),paired=stats([x['b']-x['a'] for x in rows]),raw_LENGTH_mean=st.mean(x['la'] for x in rows),filtered_LENGTH_mean=st.mean(x['lb'] for x in rows),net_changed=sum(x['a']!=x['b'] for x in rows),n_shorter=sum(x['lb']<x['la'] for x in rows),n_short_list=st.mean(x['k'] for x in rows),n_available_mean=st.mean(x['orig_k'] for x in rows))
def main():
 files=[D.parent/'src'/s for s in ['x3_run.py','x3_analyze.py','judge.py','ours_run.py','stats.py']]
 out={}
 for prefix,group in [('ours_','ours'),('','collab')]:
  files.extend([D/(prefix+n+'.json') for n in ('x3_raw','x3_readout','sample')])
  data,ref,smp=[get(x) for x in files[-3:]]
  rows=[]
  assert len(data['rows'])==100 and set(smp['S100'])=={r['idx'] for r in data['rows']}
  for r in data['rows']:
   ws=[]
   for tag in ('4o_gen','4o_gen_lc','mini_gen','mini_gen_lc'):
    x=r[tag];w=0 if x['identical'] else x['p_fwd']+x['p_rev']-1
    assert abs(w-x['W'])<1e-12
    ws.append(w)
   a,b,c,d=ws;la,lb,li=[r['len'][k] for k in ('f_ora','f_ora_lc','i_ora')]
   src=r['lc_src'];k=int(src[6:]) if src.startswith('subset') else 0
   assert 0<=k<=7 and (src=='two_shortest')==(k==0)
   assert (lb<=1.05*li)==bool(k) and (k!=7 or (la==lb and a==b))
   rows.append(dict(idx=r['idx'],a=a,b=b,mini_before=c,mini_after=d,la=la-li,lb=lb-li,k=k if k else 2,orig_k=k,original_over=la>1.05*li,length_changed=la!=lb))
  z=calc(rows)
  for label,k in [('seven_vs_seven','gen'),('filtered','gen_lc')]:
   for metric in ('mean','ci95'):
    val=z[label][metric];r=ref['4o'][k][metric]
    assert abs(val-r)<1e-12 if metric=='mean' else max(abs(u-v) for u,v in zip(val,r))<1e-12
  cuts={'all':z}
  for name,fn in [('winner_removed',lambda x:x['original_over']),('winner_feasible',lambda x:not x['original_over']),('all7',lambda x:x['orig_k']==7),('fallback',lambda x:x['orig_k']==0),('up_to3',lambda x:x['k']<=3),('4_to6',lambda x:4<=x['k']<=6)]:
   rr=[x for x in rows if fn(x)]
   cuts[name]=calc(rr)
   if rr:cuts[name]['point_contribution_to_shift']=sum(x['b']-x['a'] for x in rr)/100
  out[group]=dict(cuts=cuts,distribution=collections.Counter(str(x['orig_k']) for x in rows),mini_unfiltered=stats([x['mini_before'] for x in rows]),rows=rows)
  print(group,dict(out[group]['distribution']))
  for k,c in cuts.items():
   if c:print(k,c['n'],*[round(c[m]['mean'],4) for m in ('seven_vs_seven','filtered','paired')],round(c.get('point_contribution_to_shift',0),4),c['net_changed'])
  print('details',z['paired'],z['n_short_list'],z['raw_LENGTH_mean'],z['filtered_LENGTH_mean'])
 doc=dict(exploratory=True,old_x3_unmodified=True,seed=20261109,reps=1000,net='p_fwd+p_rev-1; p_rev already mapped back by judge.py; both sides of every subtraction use the same prompt.',subset='lc_src=two_shortest means 0 at cap, 2 in fallback. winner_removed defined by failing length before fallback, not proof of replacement. Matching score is not proof of matching text.',files={str(f.relative_to(P)):sha(f) for f in files+[Path(__file__)]},chains=out)
 file=R/'x3.json'
 if file.exists():assert get(file)==doc
 else:file.write_text(json.dumps(doc,indent=1,sort_keys=True))
if __name__=='__main__':main()
