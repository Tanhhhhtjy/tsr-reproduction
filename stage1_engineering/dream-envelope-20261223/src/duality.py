"""Independent 1D line hulls and optimal ties. Integer products only, no use of fan/clipping code."""
import itertools,math
from fractions import Fraction
def mult(v,p):
 a,b,c=v;x,y,z=p
 return a*x+b*y+c*z
def pair_edges(batch):
 # Enumerate *all* ties; then impose dominance over every competitor.
 for row,vals in enumerate(batch):
  for ii,(a,b,c) in enumerate(vals):
   for jj in range(ii+1,len(vals)):
    u,v,w=vals[jj];diff=(a-u,b-v,c-w)
    if min(diff)>=0 or max(diff)<=0:continue
    ends=[]
    for i,di in enumerate(diff):
     if di==0:ends.append([int(k==i)for k in range(3)])
     for j,dj in enumerate(diff[:i]):
      if di*dj<0:
       pt=[0,0,0];pt[i]=abs(dj);pt[j]=abs(di);ends.append(pt)
    assert len(ends)==2
    x,y=ends;lo_num=0;lo_den=1;hi_num=1;hi_den=0
    for A,B,C in vals:
     l=a-A;r=b-B;t=c-C
     m=l*x[0]+r*x[1]+t*x[2];n=l*y[0]+r*y[1]+t*y[2]
     if n>0:
      if -m*lo_den>lo_num*n:lo_num=-m;lo_den=n
     elif n<0:
      if m*hi_den<hi_num*(-n):hi_num=m;hi_den=-n
     elif m<0:break
     if lo_num*hi_den>=hi_num*lo_den:break
    else:
     start=tuple(lo_den*e+lo_num*f for e,f in zip(x,y))
     end=tuple(hi_den*e+hi_num*f for e,f in zip(x,y))
     def reduce(z):
      q=math.gcd(*z)
      return tuple(y//q for y in z)
     yield row,ii,jj,reduce(start),reduce(end)

def trajectory(batch,start,end,tag,collection):
 # f_j(t)=slope*t + offset along start + t end (t>=0).
 # Supporting hull of 1D lines. In case of an isolated exact tie, re-rank the affected topic.
 state=bytearray();right=bytearray();corner0=bytearray();corner1=bytearray()
 l,m,n=start;r,s,t=end
 events=[]
 for row,values in enumerate(batch):
  slopes=[(a*r+b*s+c*t,a*l+b*m+c*n,-h)for h,(a,b,c)in enumerate(values)]
  corner0.append(-max((q,u)for _,q,u in slopes)[-1]);corner1.append(-max((p,u)for p,_,u in slopes)[-1])
  # Remove lines which never win at a strictly positive parameter.
  top=[]
  for p,q,u in sorted(slopes):
   if top and p==top[-1][0]:top.pop()
   while top:
    v,w,_,a,b=top[-1]
    if (w-q)*b>(p-v)*a:break
    top.pop()
   if not top:top.append((p,q,u,0,1))
   else:top.append((p,q,u,w-q,p-v))
  state.append(-top[0][2]);right.append(-top[-1][2])
  for _,_,u,a,b in top[1:]:
   assert a>0 and b>0
   events.append((Fraction(a,b),row,-u))
 collection.add(bytes(corner0));collection.add(bytes(corner1))
 def install():
  collection.add(bytes(state))
  if tag:
   row,i,j=tag
   assert state[row]==i
   state[row]=j;collection.add(bytes(state));state[row]=i
 install()
 last=None
 for ratio,row,winner in sorted(events):
  if tag:
   assert row!=tag[0] and ratio!=last
   # Only two distinct topics tie. Either choice is represented on adjacent cells.
  else:
   # Possible simultaneous ties on a one dimensional constraint.
   if ratio!=last:
    if last is not None:collection.add(bytes(tied));install()
    tied=state.copy()
   d=tuple(a*ratio.denominator+b*ratio.numerator for a,b in zip(start,end))
   z=batch[row];tied[row]=max(range(len(z)),key=lambda k:mult(z[k],d))
  state[row]=winner
  if tag:install()
  last=ratio
 if not tag and last is not None:collection.add(bytes(tied));install()
 assert state==right
 return len(events)
def all_sets(raw,show=lambda *args:None):
 any_w={bytes(len(raw))};positive=any_w.copy();updates=any_w.copy()
 di={}
 for sign in itertools.product([1,-1],repeat=3):
  tag=''.join('+'if s==1 else '-'for s in sign)
  v=[[tuple(p*s for p,s in zip(t,sign))for t in row]for row in raw]
  choices=set();count=0;crossed=0
  for row,i,j,x,y in pair_edges(v):
   crossed+=trajectory(v,x,y,(row,i,j),choices);count+=1
  assert crossed%2==0
  for h in range(3):
   choices.add(bytes(max(range(len(r)),key=lambda j:r[j][h])for r in v))
  if not count:choices.add(bytes(max(range(len(r)),key=lambda j:sum(r[j]))for r in v))
  if sign==(1,1,1):positive|=choices
  any_w|=choices
  trace=set()
  if len(set(sign))>1:
   ends=[tuple(int(i!=h)for i in range(3))for h in range(3)if sign[h]==sum(sign)]
   assert all(mult(e,sign)==0 for e in ends)
   trajectory(v,*ends,None,trace)
   assert trace<=choices
   updates|=trace
  di[tag]=dict(cells=len(choices),arcs=count,crossings=crossed//2,changes=len(trace))
  show(tag,di[tag])
 return dict(nonnegative=positive,updates=updates,any=any_w),di

