from pathlib import Path
import sys,itertools
from fractions import Fraction
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from join import opened,note
check(A/'PRIORITY.md','f243a92a71aaf6f704b499297e3a5d6525f150795ff6ac5e91c76fcff6575972')
check(R/'checks/results.json','056fc0341cea8cb5fce6754889f3e2c3a16c89db9457558e669f4f07b1cfbb82')
x=opened();g=note();names={v:k for k,v in enumerate(x['allocations'])}
leng={v['key']:v['chars']for v in fresh('run/slots')if v['root']in x['rows']and v['excluded'] is None}
def trace(root,row,h,t):
 d=row['deck'];p=row['index']
 ah=p[names['h%dt0'%h]];bt=p[names['h0t%d'%t]]
 previous=p[names['h7t0']];last=p[names['h%dt%d'%(h,t)]]
 def score(j):return d[j]['s'] if j>=0 else -1
 step3=ah if score(ah)>=score(bt) else bt
 branch= 'tie'if score(ah)==score(bt)>=0 else 'T_only'if ah<0<=bt else 'T_higher'if score(bt)>score(ah)else 'H_only'if bt<0<=ah else 'H_higher'if score(ah)>score(bt)else 'empty'
 assert (last!=step3)==(branch=='tie')
 path=[previous,ah,step3,last]
 def grade(k):return 'X' if k<0 else g.get(d[k]['id'],'?')
 labels=[grade(k)for k in path]
 unknown=sorted(set(y for y in path if grade(y)=='?'))
 values=[]
 for alt in itertools.product([0,1],repeat=len(unknown)):
  opt=dict(zip(unknown,alt))
  a,b,c,e=[opt.get(k,int(grade(k)=='Y'))for k in path]
  val={'Y0':a,'Y1':b,'Y2':c,'Y3':e,'total_delta':e-a,'delta_pre_priority':c-a}
  for j,(aa,bb)in enumerate([(a,b),(b,c),(c,e)],1):
   val.update({str(j)+'_gain':int(aa<bb),str(j)+'_loss':int(aa>bb),str(j)+'_delta':bb-aa})
  assert (branch=='tie' or e==c)and (b==c or branch in ('T_only','T_higher'))
  values.append(val)
 out={s:[min(v[s]for v in values),max(v[s]for v in values)]for s in values[0]}
 if branch=='tie':
  delta=leng[d[bt]['id']]-leng[d[ah]['id']]
  kind='near' if abs(delta)<=100 else 'T_long' if delta>0 else 'H_long'
 else:delta=kind=None
 return dict(root=root,path=path,labels=labels,cell=branch,length_difference=delta,length_group=kind,stats=out)
def add(q):
 return {s:[sum(z['stats'][s][i]for z in q)for i in range(2)]for s in q[0]['stats']}if q else {}
def tally(q):
 cuts={};a=Counter();c=Counter()
 for v in q:
  if v['cell']!='tie':continue
  pair=''.join('?'if k=='?' else 'y'if k=='Y' else 'n'for k in v['labels'][2:])
  a[pair]+=1
  c['T_longer']+=v['length_difference']>0;c['H_longer']+=v['length_difference']<0;c['equal']+=v['length_difference']==0
  if pair in ('yn','ny'):
   prod=v['length_difference']*(1 if pair=='ny'else -1)
   c['unique_longer']+=prod>0;c['unique_shorter']+=prod<0;c['unique_equal']+=prod==0
 for kind in ('near','T_long','H_long','T_only','T_higher','tie','H_only','H_higher','empty'):
  sub=[v for v in q if kind in (v['length_group'],v['cell'])]
  cuts[kind]=dict(n=len(sub),stats=add(sub))
 return dict(total=add(q),cuts=cuts,paired=a,characters=c)
Q={};out={}
for h,t in [(4,3),(3,4),(7,7)]:
 k='h%dt%d'%(h,t);q=[trace(i,u,h,t)for i,u in x['rows'].items()]
 Q[k]=q;out[k]=tally(q)
 print(k,out[k]['total'],out[k]['paired'],out[k]['characters'])
 print('breakdown',[(a,u['n'],u['stats'].get('3_delta')) for a,u in out[k]['cuts'].items()])
# Only randomness in this second calculation is who is given the seventh generation slot for each root.
cc=Counter()
for a,b in zip(Q['h4t3'],Q['h3t4']):
 assert a['root']==b['root']
 assert all(z['labels'][-1]!='?'for z in (a,b))
 cc[''.join('y'if z['labels'][-1]=='Y'else 'n'for z in (a,b))]+=1
n=cc['ny']+cc['yn'];u=cc['yy']
den=2**n;dist={u+j:math.comb(n,j)for j in range(n+1)}
prob={str(b):str(Fraction(sum(m for z,m in dist.items()if z>b),den))for b in (178,190,194)}
print(cc,dist,prob)
loc=save('checks/transitions.json',Q)
record('checks/priority.json',dict(data=out,reallocation=dict(table=cc,offset=u,n=n,den=den,pdf=dist,strict_above=prob),linked=loc,inputs=used,source=sha(Path(__file__))))
