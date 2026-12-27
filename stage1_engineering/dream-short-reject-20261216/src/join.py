"""Only the new joins. Use existing eligibility, archived endpoint roles and vote decisions."""
from pathlib import Path
from collections import Counter,defaultdict
import json,hashlib,sys
R=Path(__file__).resolve().parents[1]
def d(s):return R.parent/('dream-'+s+'-20261216')
J=d('disagreement');L=d('length')
inputs={}
def get(p):
 b=p.read_bytes()
 inputs[str(p.relative_to(R.parent))]=hashlib.sha256(b).hexdigest()
 return json.loads(b)
def put(n,v):
 s=json.dumps(v,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n'
 p=R/'checks'/n
 if p.exists():assert p.read_text()==s,n
 else:p.write_text(s)
def leng(t):
 return 'R_short' if t['d']>100 else 'H_short' if t['d']< -100 else 'near'
def label(v):
 return v if v in ('YY','NN') else '?'
def keys(row):
 base=[leng(row),'all']
 if row['r']<100:base+=['R_under100']
 if row['d']>0:base+=['R_shorter_any']
 if row['d']>100 and row['r']>=100:base+=['R_short_ge100']
 gap='gap1' if row['gap']==1 else 'gap2plus'
 for s in base:
  for k in ['',row['s'],gap,row['s']+'_'+gap]:
   yield s+('_'+k if k else '')
def aggregate(rows,role):
 n=len(rows);out={'n':n}
 if role=='all_D1':
  out.update(signed_total=sum(t['d'] for t in rows),positive_total=sum(max(0,t['d']) for t in rows))
  return out
 for side in 'hr':
  out[side]={k:sum(t[side+'v']==k for t in rows)for k in ['YY','NN','?']}
 out['standalone']=dict(Counter(t['hv']+'_'+t['rv']for t in rows))
 out['both_fail']=sum(t['hv']==t['rv']=='NN'for t in rows)
 out['R_only']=sum(t['rv']=='YY'and t['hv']=='NN'for t in rows)
 out['H_only']=sum(t['hv']=='YY'and t['rv']=='NN'for t in rows)
 if role=='primary':
  out['three_way']=dict(Counter(t['hv']+'_'+t['rv']+'_'+t['pair']for t in rows))
  out['adjacent']=dict(Counter(t['pair']for t in rows))
  for a,b in [('R','H'),('H','R')]:
   grp=[t for t in rows if t['pair']==a]
   own=a.lower()+'v';oth=b.lower()+'v'
   out['win_'+a]=dict(n=len(grp),pass_self=sum(t[own]=='YY'for t in grp),fail_self=sum(t[own]=='NN'for t in grp),pass_self_other_fail=sum(t[own]=='YY' and t[oth]=='NN' for t in grp),both_fail=sum(t[own]==t[oth]=='NN' for t in grp),gap_increased=sum(t['up'] for t in grp),pass_self_gap_increased=sum(t[own]=='YY' and t['up'] for t in grp),pass_self_other_fail_gap_increased=sum(t[own]=='YY'and t[oth]=='NN' and t['up'] for t in grp))
  out['R_dual_wins_over_long_and_both_nonpass']=sum(t['pair']=='R' and t['hv']==t['rv']=='NN'for t in rows if t['d']>100)
 return out
def groups(data,k):
 a=defaultdict(list)
 for t in data:
  for g in keys(t):a[g].append(t)
 return {g:aggregate(v,k)for g,v in a.items()}
def join():
 a=get(J/'rows.json'); intake=get(J/'checks/intake.json')
 w=set(get(d('supply')/'checks/withdrawn.json'))|set(get(d('opportunity')/'checks/withdrawn.json'))
 ab={t['archive_id']:t for t in get(L/'checks/endpoint-rows.json')}
 fixed=get(d('pair-shift')/'inputs/mapping.json')
 tr=get(L/'checks/pairs.json')
 idx={v['i']:v for v in tr}
 assert len(idx)==len(tr)
 parts={'primary':[],'legacy':[]}
 for i,t in a.items():
  if i in w or 'R' not in t['votes']:continue
  z=intake[i];u=idx[int(i)]
  assert z['q']==t['q'] and z['R_locked']==z['hashes']['R']and not z['R_markup']
  assert (t['negative_source'],t['length']['H'],t['length']['R'],z['scores']['H'],z['scores']['R'])==(u['s'],u['h'],u['r'],u['hi'],u['lo'])
  e={k:u[k]for k in ['j','s','d','h','r','gap']}
  e.update(id=i,hv=label(t['votes']['H']),rv=label(t['votes']['R']))
  if t['panel']=='extension':
   f=fixed[i];h=ab[i]
   assert (int(f['raw_index_zero_based']),f['q'],f['H'],f['R'])==(u['j'],t['q'],z['hashes']['H'],z['hashes']['R'])
   assert h['hm']==t['votes']['H'] and h['rm']==t['votes']['R']
   e.update(pair=h['pair'],up=h['margin']>0)
   parts['primary'].append(e)
  else:
   assert t['panel']=='old' and i not in ab
   parts['legacy'].append(e)
 assert len(parts['primary'])==len(ab)==139 and len(parts['legacy'])==56
 for role,rows in parts.items():
  rows.sort(key=lambda x:int(x['id']))
  for z in rows:z['stratum']=leng(z)
 return parts,tr
def go():
 parts,tr=join()
 result={k:groups(z,k)for k,z in parts.items()}
 result['all_D1']=groups(tr,'all_D1')
 put('cross.json',result);put('used.json',parts);put('inputs.json',inputs)
 for role,c in result.items():
  print(role,'n / H votes / R votes / both rejected / H wins & passes / R wins & passes / latter and H fails / direction amplified / gross char gap')
  for k in ['R_short','R_short_M0','R_short_Mi','R_short_gap1','R_short_gap2plus','R_short_M0_gap1','R_short_M0_gap2plus','R_short_Mi_gap1','R_short_Mi_gap2plus','R_under100','near','H_short']:
   z=c.get(k,{})
   print(k,z.get('n',0),*((str([z[side].get(key,0)for key in ('YY','NN','?')]) for side in 'hr') if role!='all_D1' and z else []),z.get('both_fail',''),z.get('win_H',{}).get('pass_self',''),*[z.get('win_R',{}).get(m,'')for m in ['pass_self','pass_self_other_fail','pass_self_other_fail_gap_increased']],z.get('positive_total',''))
if __name__=='__main__':go()
