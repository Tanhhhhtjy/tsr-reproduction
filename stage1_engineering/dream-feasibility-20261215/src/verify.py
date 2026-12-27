"""Independent CPU checks. Reread old machine results; recombine stats without importing the scanner."""
from pathlib import Path
from collections import Counter
import hashlib,math,statistics as stat,json,random,itertools,struct
import numpy as np
R=Path(__file__).resolve().parents[1];P=R.parents[1]
B=R.parent/'judge-stage1-20261119/rebuild';D=B/'run/models'
def get(p):return json.loads(p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def eq(a,b):
 if not math.isclose(a,b,rel_tol=1.e-10,abs_tol=1.e-14):raise AssertionError((a,b))
def check_old():
 a=get(R/'x3.json')
 r=get(R/'replay.json');m=get(R/'admission.json')
 assert m['index']==digest(R/'replay.json')
 for k,v in a['files'].items():assert digest(P/k)==v
 for s,h in m['source'].items():assert digest(B/'src/frozen/src'/s)==h
 assert all(h==get(B/'run-files-sha256.json')[n] for n,h in m['inputs'].items())
 assert len(set(z['idx'] for z in r['rows']))==100 and [z['idx'] for z in r['rows']]==[z['idx'] for z in m['rows']]
 assert r['n_cached_requests']==len(r['full_cache_checksums'])==3232
 groups={}
 for label,prefix in [('ours','ours_'),('collab','')]:
  ref=get(P/('tsr-diag-20261109/out/'+prefix+'x3_raw.json'))['rows']
  def net(d):return 0 if d['identical'] else (d['p_fwd']-.5)+(d['p_rev']-.5)
  pairs=np.array([[net(z['4o_gen']),net(z['4o_gen_lc'])] for z in ref],dtype='d')
  gr=a['chains'][label];assert len(gr['rows'])==len(ref)==100
  if label=='ours':
   assert all(x['idx']==u['idx'] and x['n_f']==u['orig_k'] and x['over']==u['original_over'] for x,u in zip(r['rows'],gr['rows']))
   assert all(x['lc_replaced'] or abs(s-t)<1e-10 for x,(s,t) in zip(r['rows'],pairs))
  g=random.Random(20261109)
  ix=np.array([[g.choice(range(100)) for i in range(100)] for j in range(1000)])
  for k,x in zip(['seven_vs_seven','filtered','paired'],(pairs[:,0],pairs[:,1],pairs[:,1]-pairs[:,0])):
   base=gr['cuts']['all'][k]
   eq(base['mean'],np.mean(x))
   lim=np.sort(x[ix].mean(1))
   for j,t in zip([25,974],base['ci95']):eq(lim[j],t)
  groups[label]=True
 assert sum(x['changed_if_joint'] for x in m['rows'])==m['counts']['actual_changed_on_joint']
 assert sum(x['route']=='Mf_tie' and x['Mi_max']==x['Mf_max']==5 for x in m['rows'])==m['counts']['Mf_tie_5']
 return dict(source_hashes=True,old_summary_and_paired_bootstrap=groups,shortlist_and_changed_text_join=True,d2_subset_rows=m['n'],cached_request_digest_count=r['n_cached_requests'])
def combine(seq):
 keys=seq[0].keys()
 return {k:math.fsum(x[k] for x in seq) for k in keys}
def raw_sample(key,meta):
 out=[]
 for a in ['M0','Mf0','M1','Mf1']:
  p=D/a
  name=get(p/'model.safetensors.index.json')['weight_map'][key];assert a+'/'+name in meta['shards']
  with (p/name).open('rb') as f:
   n=struct.unpack('<Q',f.read(8))[0]
   d=json.loads(f.read(n))[key];start,end=d['data_offsets']
   f.seek(8+n+start)
   x=(np.frombuffer(f.read(end-start),'<u2').astype('<u4')*65536).view('<f4')
   out.append(x.astype('d'))
 return out
def check_slice(key,q,meta):
 b,p,c,f=raw_sample(key,meta)
 a,h,x=p-b,c-b,f-c
 for d,z in zip(['F0','H','F1'],(a,h,x)):
  eq(z@z,q[d+'_ss']);assert np.count_nonzero(z)==q[d+'_nnz']
 for k,u,v in [('F0_H',a,h),('F0_F1',a,x),('H_F1',h,x)]:
  eq(u@v,q[k+'_dot']);assert np.count_nonzero(u*v>0)==q[k+'_same']
  assert np.count_nonzero((u!=0)&(v!=0))==q[k+'_both']
 def rnd(z):
  bits=z.view('<u4');mant=bits&65535
  up=(mant>32768)|((mant==32768)&((bits&65536)!=0))
  return (((bits>>16)+up.astype('<u4'))<<16).view('<f4').astype('d')
 for alpha in [1.15,1.3,1.5,2.,2.5,3.,.3]:
  k,u,v,t=('hist03',f,h,0.) if alpha==.3 else ('x'+str(alpha),c,x,x)
  m=rnd(u.astype('f')+np.float32(alpha)*v.astype('f'))-u
  eq(m@m,q[k+'_ss']);eq(m@v,q[k+'_dot'])
  assert np.count_nonzero(m-t)==q[k+'_move']
 return len(b)
def verify_block(z,t):
 assert t['n']==z['n']
 out={}
 for s,v in t['directions'].items():
  assert v['nnz']==z[s+'_nnz']
  eq(v['norm']**2,z[s+'_ss']);eq(v['fraction'],z[s+'_nnz']/z['n'])
 for k,v in t['cosine'].items():
  a,b=k.split('_')
  if v['cos'] is None:assert not z[a+'_ss'] or not z[b+'_ss'];continue
  cosine=z[k+'_dot']/math.sqrt(z[a+'_ss'])/math.sqrt(z[b+'_ss'])
  eq(v['cos'],cosine);eq(v['explained_best_scalar'],cosine**2)
  eq(v['scale'],z[k+'_dot']/z[a+'_ss'])
  if z[k+'_both']:eq(v['same_sign_overlap'],z[k+'_same']/z[k+'_both'])
  out[k]=cosine
 for k,v in t['bf16'].items():
  ss=z['H_ss'] if k=='hist03' else z['F1_ss']
  if not ss:continue
  eq(v['projection_ratio'],z[k+'_dot']/ss)
  eq(v['norm_ratio'],math.sqrt(z[k+'_ss']/ss))
  if z[k+'_ss']:eq(v['cos'],z[k+'_dot']/math.sqrt(ss*z[k+'_ss']))
  assert v['changes']==z[k+'_move']
 return out
def verify_weights():
 y=get(R/'geometry.json');t=get(R/'checks/tensors.json')
 assert digest(R/'checks/tensors.json')==y['reread_hash'] and digest(R/'src/weight_scan.py')==y['meta']['code']
 assert len(t)==291 and len(y['meta']['shards'])==16
 for path,h in y['meta']['shards'].items():
  a,s=path.split('/');assert h==get(D/a/'.done.json')['files'][s]
 z=combine(list(t.values()));verify_block(z,y['total'])
 assert z['n']==8030261248
 layerstats={};samples={}
 for l in y['layers']:
  if l.isdecimal():
   group=[v for k,v in t.items() if k.startswith('model.layers.'+l+'.')];assert len(group)==9
  else:group=[t[l]]
  d=verify_block(combine(group),y['layers'][l])
  if l.isdecimal():layerstats[l]=d
 for k in t:
  if 'layernorm' in k or k=='model.norm.weight' or k in ('model.layers.0.self_attn.k_proj.weight','model.layers.15.self_attn.v_proj.weight','model.layers.31.self_attn.k_proj.weight'):
   samples[k]=check_slice(k,t[k],y['meta'])
 dist={}
 for pair in ('F0_F1','F0_H','H_F1'):
  a=[x[pair] for x in layerstats.values()]
  dist[pair]=dict(n=len(a),lo=min(a),median=stat.median(a),hi=max(a),positive=sum(v>0 for v in a))
 h=z['H_ss'];f=z['F1_ss'];g=z['F0_ss']
 alt=(z['H_F1_dot']-z['F0_F1_dot'])/math.sqrt(f*(h+g-2*z['F0_H_dot']))
 actual={}
 for a in [1.15,1.3,1.5,2.,2.5,3.]:
  v=y['total']['bf16']['x'+str(a)]
  d=math.sqrt(max(0,1+v['norm_ratio']**2-2*v['projection_ratio']))
  actual[str(a)]=dict(extra_norm_rel_F1=d,extra_cos_vs_F1=(v['projection_ratio']-1)/d if d else None,extra_projection_retention=(v['projection_ratio']-1)/(a-1))
 v=y['total']['bf16']['hist03']
 actual['hist03']=dict(extra_norm_rel_F1=v['norm_ratio']*math.sqrt(h/f),extra_cos_vs_H=v['cos'],extra_projection_retention=v['projection_ratio']/.30)
 return dict(formula_and_sha=True,n=len(t),layer_stats=dist,n_raw_tensors=len(samples),n_raw_coordinates=sum(samples.values()),raw_recheck=samples,posthoc_correction_H_minus_F0_cos_F1=alt,additional_motion_from_Mf1=actual)
def main():
 d=dict(metadata_and_bootstrap=check_old(),geometry=verify_weights())
 d['sample_precision']=get(R/'checks/master.json')['total']
 d['verification_script']=digest(Path(__file__))
 p=R/'checks/verification.json'
 if p.exists():assert get(p)==d
 else:p.write_text(json.dumps(d,indent=1,sort_keys=True)+'\n')
 print(d['geometry']['layer_stats'],d['geometry']['additional_motion_from_Mf1'])
 print('PASS')
if __name__=='__main__':main()

