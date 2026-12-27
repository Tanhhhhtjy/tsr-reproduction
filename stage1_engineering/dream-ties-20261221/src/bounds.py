"""Feasible outcomes under the previously archived votes, before applying a selector."""
import sys,os,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orig import *
def ledger():
 r=archive(C,'checks/opportunity-rows.json')
 opp={x['q']:x for x in r}
 h=archive(C,'checks/past-rows.json')
 exp={v['i']:v for v in archive(K,'checks/schedule.json')}
 im=archive(V,'checks/feasibility.json')['manifest']
 fixed={b['q']:b for b in im if not b['training_overlap']}
 assert len(opp)==140 and len(fixed)==124
 p,t,arms=source()
 out=[]
 for i,a in sorted(arms.items()):
  if a=='exposed':continue
  r=p[i];vs=r['top'];gr=[w['grade'] for w in vs]
  item=dict(i=i,q=r['q'],role=a,k=len(gr),m=r['m'],g=gr,slot=[w['slot'] for w in vs],key=[w['key'] for w in vs],chars=[w['chars'] for w in vs],Y=gr.count('Y'),N=gr.count('N'),U=gr.count('U'),prior=gr[0] if gr else None)
  if a=='fresh':
   if not ('Y' in gr and 'N' in gr):continue
   item.update(kind=r['kind'],all5=r['k']==r['m'])
  else:
   d=h[int(i)];v=exp[int(i)];o=opp[r['q']]
   assert d['q']==r['q'] and int(i)==d['i'] and v['case']=='block' and v['processed']
   assert o['h']==gr[0] and not o['R_in_top']
   assert d['current_slots']==7
   assert d['current_all_5']==(d['class_id']=='added')
   ix=fixed.get(r['q'])
   if ix:assert ix['prior']==vs[0]['key']
   item.update(kind=d['class_id'],all5=d['current_all_5'],R=o['r'],old_direct=o['old_direct'],step=v['step'],rival=item['key'].index(ix['rival']) if ix else None)
  out.append(item)
 assert len(out)==138+115
 return out
def freq(a,p):return sum(bool(p(x)) for x in a)
def strict(a,b):return a=='Y' and b=='N'
def baselines(rows):
 t=[z for z in rows if z['R']!=None];yn=[z for z in rows if z['Y']*z['N']]
 use=[z for z in rows if z['k']>=2]
 def select(z,f):
  if f=='H':return 0
  return (min if f=='shortest' else max)(range(z['k']),key=z['chars'].__getitem__)
 data={}
 for f in ['H','shortest','longest']:
  tag=lambda z:z['g'][select(z,f)]
  data[f]=dict(grade=Counter(tag(x) for x in rows),joint=freq(t,lambda x:strict(tag(x),x['R'])),Y_if_mixed=freq(yn,lambda x:tag(x)=='Y'))
 by={}
 for a in ['Y','N','U',None]:
  xx=[z for z in rows if z['R']==a]
  by[str(a)]=dict(n=len(xx),prior=Counter(z['prior'] for z in xx),exists_Y=freq(xx,lambda x:x['Y']),exists_N=freq(xx,lambda x:x['N']),both=freq(xx,lambda x:x['Y']*x['N']),bad_prior_to_good=freq(xx,lambda x:x['prior']=='N' and x['Y']),lost_to_R=freq(xx,lambda x:x['old_direct']=='under'),lost_to_R_with_other_good=freq(xx,lambda x:x['old_direct']=='under' and x['Y']))
 return dict(n=len(rows),available=sum(z['k'] for z in rows),R_known=len(t),movable=freq(rows,lambda x:len(set(x['g']))>1),N_at_top=freq(rows,lambda z:z['N']),possible_Y=freq(rows,lambda x:x['Y']),possible_pass_fixed=freq(t,lambda z:z['Y'] and z['R']=='N'),possible_both_within=len(yn),all_Y=freq(rows,lambda x:x['Y']==x['k']),all_N=freq(rows,lambda x:x['N']==x['k']),uncertain_only=freq(rows,lambda x: x['U'] and not x['Y']),existing_N_other_Y=freq(rows,lambda z:z['prior']=='N' and z['Y']),exact_by_R=by,selectors=data,uniform_Y=sum(z['Y']/z['k'] for z in rows),uniform_joint=sum(z['Y']/z['k'] for z in t if z['R']=='N'),uniform_pair=sum((z['Y']*z['N'])/(z['k']*(z['k']-1)) for z in use),nonempty_pair=len(use),old_direct=Counter(z['old_direct'] for z in t),prior_Y_under=freq(t,lambda z:z['prior']=='Y' and z['old_direct']=='under'),lost_to_R_with_other_good=freq(t,lambda x:x['old_direct']=='under' and x['Y']),all_3_roles=Counter(z['kind'] for z in rows))
if __name__=='__main__':
 assert not os.environ.get('CUDA_VISIBLE_DEVICES')
 r=ledger()
 rows=[v for v in r if v['role']=='old']
 b={k:baselines(z) for k,z in dict(all=rows,all5=[x for x in rows if x['all5']],rest=[x for x in rows if not x['all5']]).items()}
 print(canon(b['all5']))
 for k,v in b.items():print(k,v['n'],v['possible_Y'],v['possible_pass_fixed'],v['possible_both_within'],v['selectors'],v['uniform_Y'])
 write('checks/bounds.json',dict(pins=used,counts=b,program=hfile(Path(__file__)),rows=write('checks/vote-rows.json',r)))

