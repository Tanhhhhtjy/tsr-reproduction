"""Exact upper envelopes by clipping the positive simplex in each sign orthant; no grades."""
import math,itertools
from collections import defaultdict,Counter
from fractions import Fraction
OCTAVES=tuple(itertools.product((1,-1),repeat=3))
AXES=((1,0,0),(0,1,0),(0,0,1))
def report_signs(s):return ''.join('+' if k>0 else '-'for k in s)
def project(raw,s):return [[(a*s[0],b*s[1],c*s[2]) for a,b,c in topic]for topic in raw]
def dot(a,b):return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def minus(a,b):return (a[0]-b[0],a[1]-b[1],a[2]-b[2])
def primitive(x,y,z):
 d=math.gcd(x,y,z);assert d
 return x//d,y//d,z//d
def meet(a,b,l,r):
 # l,r have opposite signs, coordinates ray-normalized.
 p=abs(r);q=abs(l)
 return primitive(a[0]*p+b[0]*q,a[1]*p+b[1]*q,a[2]*p+b[2]*q)
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def split(poly,n):
 out=[];prev=poly[-1];pp=dot(n,prev)
 for curr in poly:
  cc=dot(n,curr)
  if (cc<0<pp)or(pp<0<cc):out.append(meet(prev,curr,pp,cc))
  if cc>=0:out.append(curr)
  prev=curr;pp=cc
 return out
def clip(vectors):
 chords=[];verts=set(AXES);wo=Counter();vertex_owner={}
 for i,v in enumerate(vectors):
  # Closed winner polygons. Detect lower-dimensional and non-general position cases.
  sides=defaultdict(list);polys=0;pts=set()
  for a,p in enumerate(v):
   poly=list(AXES)
   for b,q in enumerate(v):
    if b==a:continue
    d=minus(p,q)
    assert d!=(0,0,0)
    if min(d)>=0:continue
    poly=split(poly,d)
    if not poly:break
   if not poly:continue
   if len(poly)<3:raise ValueError(('flat winner',i,a))
   assert len(poly)==len(set(poly)) and all(dot(cross(poly[j-2],poly[j-1]),poly[j])>0 for j in range(len(poly)))
   polys+=1
   for j,R in enumerate(poly):sides[tuple(sorted((poly[j-1],R)))].append(a)
   pts.update(poly)
  assert polys>=1
  for u in pts:
   if u in AXES:continue
   if u in vertex_owner:raise ValueError(('shared vertex',i,vertex_owner[u]))
   vertex_owner[u]=i
  verts.update(pts);wo['individual_regions']+=polys
  for (u,w),ab in sides.items():
   boundary=any(l==r==0 for l,r in zip(u,w))
   assert len(ab)==(1 if boundary else 2)
   if boundary:continue
   a,b=ab;d=minus(v[a],v[b])
   assert dot(d,u)==dot(d,w)==0 and min(d)<0<max(d)
   assert a<b
   chords.append((u,w,i,a,b,d))
 return chords,verts,wo
def starts(v,z,t):
 # At a vertex and immediately after it on an edge.
 win=[];go=[]
 for b in v:
  s=[dot(r,z)for r in b];m=max(s);k=s.index(m)
  win.append(k)
  if s.count(m)==1:go.append(k)
  else:go.append(max((h for h,q in enumerate(s) if q==m),key=lambda h:dot(b[h],t)))
 return bytes(win),bytearray(go)
def direct(v,u):
 return bytes(max(range(len(a)),key=lambda i:dot(a[i],u))for a in v)
def intersections(es):
 lists=[[]for _ in es];n=0
 for s,(p,q,i,a,b,d)in enumerate(es):
  for j in range(s):
   r,t,l,c,f,y=es[j]
   if l==i:continue
   v=dot(d,r);w=dot(d,t)
   if (v<0 and w<0)or (v>0 and w>0):continue
   g=dot(y,p);h=dot(y,q)
   if (g<0 and h<0)or(g>0 and h>0):continue
   if 0 in (v,w,g,h):raise ValueError(('distinct subjects meet at endpoint',i,l))
   assert g*h<0 and v*w<0
   lists[s].append((Fraction(abs(g),abs(h)),l,c,f)if g>0 else(Fraction(abs(g),abs(h)),l,f,c))
   lists[j].append((Fraction(abs(v),abs(w)),i,a,b)if v>0 else(Fraction(abs(v),abs(w)),i,b,a))
   n+=1
 return lists,n
def sweep(v):
 """Visit every adjacent open region around each arc. Include chart corners and all breakpoints."""
 es,vertices,counters=clip(v)
 lists,n=intersections(es)
 patterns=set();boundary=set()
 for z in AXES:boundary.add(direct(v,z))
 for (p,q,i,a,b,d),lst in zip(es,lists):
  start,now=starts(v,p,q);end,last=starts(v,q,p)
  boundary.update((start,end))
  assert now[i]==last[i]==a
  def both():
   now[i]=a;patterns.add(bytes(now));now[i]=b;patterns.add(bytes(now));now[i]=a
  both()
  prev=Fraction(0)
  for x,j,old,new in sorted(lst):
   if x==prev:raise ValueError('multiple crossings on one ray')
   assert now[j]==old and j!=i
   now[j]=new;both()
   prev=x
  assert now==last
 if not es:patterns.add(direct(v,(1,1,1)))
 # Every region is convex and connected. Euler's formula on the full disk, including its border.
 perimeter=sum(0 in t for t in vertices)
 euler=len(es)+2*n+perimeter-len(vertices)-n+1
 assert len(patterns)==euler==1+counters['individual_regions']-len(v)+n,(len(patterns),euler)
 if not boundary<=patterns:raise ValueError('isolated boundary decisions need dedicated support')
 counters.update(dict(cells=len(patterns),arcs=len(es),vertices=len(vertices),perimeter=perimeter,crossings=n))
 return patterns,counters
def section(v,s):
 # A+B+C=0 in the unflipped coordinate system. A segment in each mixed octant.
 if abs(sum(s))==3:return set()
 p,q=[tuple(a+b for a,b in zip(AXES[i],AXES[j]))for i,j in itertools.combinations(range(3),2)if s[i]!=s[j]]
 vals={direct(v,p),direct(v,q)}
 events=defaultdict(set)
 left=bytearray();right=bytearray()
 for i,r in enumerate(v):
  c=[dot(a,p)for a in r];h=[dot(a,q)for a in r]
  left.append(max(range(len(c)),key=lambda k:(c[k],h[k])))
  right.append(max(range(len(c)),key=lambda k:(h[k],c[k])))
  for k,l in itertools.combinations(range(len(c)),2):
   d=c[k]-c[l];e=h[l]-h[k]
   if d*e<=0:continue
   a=abs(e);b=abs(d)
   if all(c[k]*a+h[k]*b>=x*a+y*b for x,y in zip(c,h)):
    events[Fraction(b,a)].add(i)
 vals.add(bytes(left))
 for t,active in sorted(events.items()):
  z=tuple(x*t.denominator+y*t.numerator for x,y in zip(p,q))
  at=bytearray(left)
  for i in active:
   a=v[i];at[i]=max(range(len(a)),key=lambda j:dot(a[j],z))
   left[i]=max(range(len(a)),key=lambda j:(dot(a[j],z),dot(a[j],q)))
  vals.add(bytes(at));vals.add(bytes(left))
 assert left==right
 return vals
def compute(x,emit):
 bags={k:{bytes(len(x))}for k in ('nonnegative','updates','any')}
 diary={}
 for s in OCTAVES:
  v=project(x,s)
  cells,info=sweep(v)
  line=section(v,s)
  assert line<=cells
  tag=report_signs(s)
  if tag=='+++':bags['nonnegative'].update(cells)
  bags['updates'].update(line);bags['any'].update(cells)
  diary[tag]={**info,'changes':len(line)}
  emit(tag,dict(diary[tag]))
 return bags,diary

