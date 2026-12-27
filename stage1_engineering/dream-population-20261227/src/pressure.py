"""Sensitivity, same fixed data. No role of sample inclusion in altering any old row."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from estimate import *
check(A/'SENSITIVITY.md','9e7610d5c6a23e91fccde8f019c57c45cd67d7eed1cc392925ec1989c6ba18ef')
u=prior('summary.json')
D,r,S,Evs,_,_,_=get()
def qualify(duo,ids,free):
 tab=Counter()
 for i in ids&all300:
  entry=S.get(i,{})
  def assess(k,yes,no):
   val=entry.get(k)
   if val is None:return '?'
   if val==yes:return '+'
   return '-'if val==no or not free else'?'
  a=assess('H','YY','NN');b=assess('B','YY','NN')if duo and r[i]['distinct']else a
  nr=assess('R','NN','YY')
  h='+'if '+'in(a,b)else'-'if a==b=='-'else'?'
  tab[h+nr]+=1
 t={a+b:tab[a+b]for a in '+-?'for b in '+-?'}
 n=sum(t.values())
 return dict(cross=t,absent_exemplar=sum(v for k,v in t.items()if k[0]=='-'),absent_reject=sum(v for k,v in t.items()if k[1]=='-'),
   both_missing=t['--'],max_if_only_R_changes=sum(v for k,v in t.items()if k[0]!='-'),max_if_only_exemplar_changes=sum(v for k,v in t.items()if k[1]!='-'),
   max_known_roles=sum(v for k,v in t.items()if '-'not in k),sample=n)
def press(ids,free,primary):
 n=len(ids);t=len(ids&T);st=len(ids&J)
 N=n-st-43
 def at(x,y):return n-x-lower(N,t,y,400)
 def count(include,edges):
  lab={i:outcomes(S.get(i,{})if i in include else {},Evs.get(i,{})if edges and i in include else {},r[i]['distinct'],free)['joint_best']for i in ids&all300}
  x=sum(lab[i]=='f' for i in ids&J);y=sum(lab[i]=='f' for i in ids&T)
  return dict(strict_negative=x,random_negative=y,upper=at(x,y),known_only_upper= n-x-y,observed_max=len(lab)-x-y)
 views={'all':count(all300,True),'remove_first100':count(all300-h100,True),'direct_topics_alone':count(set(Evs),True),'single_no_direct':count(all300,False)}
 A=views['all'];x=A['strict_negative'];y=A['random_negative']
 assert A['upper']==primary['design']['free']['400'][1] and A['observed_max']==primary['sample_only'][1]
 path=[]
 for k in range(x+y+1):
  high,j=max((at(x-i,y-(k-i)),i) for i in range(max(k-y,0),min(x,k)+1))
  path.append(dict(removed=k,upper=high,from_census=j,from_random=k-j))
  if high*2>=n:break
 return dict(views=views,least_to_half=path[-1]['removed'],first_to_half=path)
result={}
for name,ids in [('all',D),('added',{i for i,v in r.items()if v['group']=='added'})]:
 result[name]={}
 for code in ('review_rule','all_uncertain_free'):
  z=code!='review_rule';base=u['domains'][name][code]
  result[name][code]=out=dict(H=qualify(False,ids,z),HB=qualify(True,ids,z),both=press(ids,z,base['joint_best']))
  print(name,code,out['HB']['cross'],out['HB']['max_if_only_R_changes'],out['HB']['max_if_only_exemplar_changes'],out['both']['least_to_half'],out['both']['first_to_half'][-1])
  print({k:v['upper']for k,v in out['both']['views'].items()})
print(save('checks/sensitivity.json',dict(data=result,source=sha(Path(__file__)),summary=sha(R/'summary.json'),after=True,plan=sha(A/'SENSITIVITY.md'))))
