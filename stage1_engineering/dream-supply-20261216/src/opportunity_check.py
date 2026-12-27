from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from recount import archive,read,fp,save,B,J
r,meta=archive()
raw1=read(B/'run/data/iter1/1_future_judgement.json')
raw2=read(B/'run/data/iter1/1_chosen_judgement.json')
n=read(J/'rows.json')
o=read('checks/opportunity.json');u=read('checks/opportunity-by-topic.json');V=set()
assert o['by_topic']==fp('checks/opportunity-by-topic.json')
c=collections.Counter()
for k in r:
 h=[(a,j,y) for a in 'BH' for j,(s,y,_,_) in enumerate(r[k][a]) if s==5 and y]
 a,j,w=h[0]; assert a=='B' and w==n[k]['votes']['B']
 if w=='YY':continue
 p={a: [i for b,i,m in h if b==a and m=='YY'] for a in 'BH'}
 if not p['B'] and not p['H']:continue
 V.add(k)
 target=raw1[int(k)]['responses'][j]
 pool={(a,d[int(k)]['responses'][i])for a,d in [('B',raw1),('H',raw2)] for i in p[a]}
 assert all(x.strip()!=target.strip() for _,x in pool)
 L=[len(x) for _,x in pool];t=len(target); flags=u[k]['stats']
 assert (u[k]['min_delta'],u[k]['max_delta'],u[k]['nearest_gap'])==(min(L)-t,max(L)-t,min(abs(x-t) for x in L))
 sig={'n':1,'has_B':bool(p['B']),'has_H':bool(p['H']),'both':bool(p['B'] and p['H']),'h_selected':n[k]['votes']['H']=='YY','B_NN':w=='NN','R_NN':n[k]['votes'].get('R')=='NN','B_and_R_NN':w==n[k]['votes'].get('R')=='NN','min_abs_100':any(t-100<=x<=t+100 for x in L),'min_abs_20pct':any(4*t<=5*x<=6*t for x in L),'same_or_shorter':min(L)<=t,'strictly_shorter':min(L)<t,'max_increase_100':min(L)<=t+100,'B_same_or_shorter':any(len(x)<=t and a=='B' for a,x in pool),'unique':len(set(x.strip() for a,x in pool))}
 sig['single']=sig['unique']==1
 assert sig==flags;c.update(sig)
assert V==set(u) and c==o['groups']['all']
save('checks/opportunity-check.json',dict(verified=True,retained=len(r),topics=len(V),stats=c,code=fp(__file__),output=fp('checks/opportunity.json')))
print('OK',len(V))
