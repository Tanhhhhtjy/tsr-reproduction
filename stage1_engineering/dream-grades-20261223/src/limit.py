"""Evaluate feasibility after freezing all order cells; disclose aggregate bounds only."""
from pathlib import Path
import sys,math,itertools
from fractions import Fraction
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
plan()
check(R/'checks/lock.json','84cc8f58494c8b2f6c8c65c75c0dd2d8bffb2ee38653ab636052f082ec95f6a4')
lock=get('checks/lock.json')
assert lock['independent'] and get('checks/fixtures.json')['passed']
check(R/'checks/events.json',get('checks/isolated.json')['events'])
check(R/'checks/legacy-order.json',lock['legacy'])
ev=get('checks/events.json');comp=ev['comparisons'];t1=get('checks/legacy-order.json');tab=load_strengths()
W=2*len(ev['cuts'])+1
sg=np.zeros((W+1,len(comp)),dtype=np.int8);sg[-1]=t1
members={};filt={}
for j,v in enumerate(comp):
 order=sorted(tab[v['root']]['rows']);a,b=order[v['i']],order[v['j']]
 tilt=v['near_infinity_T'];sg[:W,j]=tilt
 for e in v['points']:
  tilt=-tilt;sg[2*e+1,j]=0;sg[2*e+2:W,j]=tilt
 for key,side in [((v['root'],a,b),1),((v['root'],b,a),-1)]:
  members[key]=j,side;filt[key]=v['dominator']*side
assert (sg[:W]==sg[-1]).all(axis=1).any()
archive=ties('checks/scored-rows');ref=ties('checks/stats')
marks=Counter();winners=[];old_rows=[];pool=Counter()
matrices={('fresh',k):[]for k in ('near','all')}
for g in archive:
 i=g['i'];oldp=g['role']=='old';V=g['g'];labels=g['key'];m=len(labels)
 assert m==len(V)==len(g['chars'])==g['k']
 if not oldp:
  assert set(V)<={'Y','N','U','unread'} and i in tab
  assert all((x in ('Y','N'))==(y is not None)==(k in tab[i]['rows'])for x,y,k in zip(V,g['scores'],labels))
  ix=[j for j,k in enumerate(labels)if k in tab[i]['rows']]
  marks['fresh_previously_unread']+=V.count('unread');marks['fresh_unresolved']+=V.count('U')
  g={**g,**{k:[g[k][j]for j in ix]for k in ('g','key','chars','scores')}}
  V=g['g'];labels=g['key'];m=len(V)
 assert set(V)<=set('YNU')
 if i not in tab:
  assert oldp and not g['run']and len(set(V))==1
  marks['constant_omitted']+=1
  winners.append(np.zeros(W+1,dtype='u1'));old_rows.append(g);continue
 assert set(labels)==set(tab[i]['rows'])
 assert (g['role']==tab[i]['tag'])
 losses=np.zeros((W+1,m),dtype='i1');ruled=set()
 for j,k in itertools.combinations(range(m),2):
  key=i,labels[j],labels[k];u,sgn=members[key]
  arr=sg[:,u]*sgn
  assert arr[-1]==int(g['scores'][j]>g['scores'][k])-int(g['scores'][k]>g['scores'][j]),(i,j,k)
  losses[:,j]+=arr<0;losses[:,k]+=arr>=0
  if filt[key]:ruled.add(j if filt[key]<0 else k)
  if oldp:
   marks['old_pairs']+=1;marks['old_pairs_always_strict']+=int(bool(filt[key]))
   marks['old_pairs_unchanged_T']+=int(not comp[u]['points'])
 assert np.array_equal(np.sort(losses,axis=1),np.tile(np.arange(m),(W+1,1)))
 if oldp:
  v=np.argmin(losses,axis=1).astype('u1')
  assert v[-1]==g['pick'] and V[v[-1]]==g['outcome']['J1']
  assert not set(v)&ruled
  winners.append(v);old_rows.append(g);marks['measured']+=1
  marks['variable_choice']+=int(len(set(v))>1)
  marks['variable_grade']+=int(len(set(V[w]for w in set(v)))>1)
  marks['variable_success']+=int(len(set(V[w]=='Y'for w in set(v)))>1)
  marks['ruled_out']+=len(ruled);marks['strict_at_top']+=int(len(ruled)==m-1)
  marks['can_reach']+=len(set(v))
  if 'Y'in V:
   marks['has_Y_measured']+=1
   marks['no_Y_for_any_T']+=int(not any(V[x]=='Y'for x in set(v)))
   marks['all_Y_dominated']+=int(all(k in ruled for k,h in enumerate(V)if h=='Y'))
   marks['wrong_strict_at_top']+=int(len(ruled)==m-1 and V[v[-1]]!='Y')
  continue
 for cl in ('all','near'):
  allpairs=[];weakest=[];highest=[];ind=[];nin=0
  for a,k in enumerate(V):
   if k!='Y':continue
   for b,t in enumerate(V):
    if t!='N' or (cl=='near' and abs(g['chars'][a]-g['chars'][b])>100):continue
    key=i,labels[a],labels[b];j,dir=members[key]
    allpairs.append(sg[:,j]*dir);weakest.append(filt[key]==-1);highest.append(filt[key]==1)
    ind.append(int((sg[:W,j]*dir).max()));nin+=int(not comp[j]['points'])
  if allpairs:matrices['fresh',cl].append((len(allpairs),np.sum(allpairs,axis=0,dtype='i2'),sum(weakest),sum(highest),sum(ind),nin))
pick=np.array(winners).T;n=len(old_rows);ix=np.arange(n)
assert pick.shape==(W+1,138) and marks['measured']==71 and len(tab)==186
refA=np.zeros((n,7),dtype=bool);anchors=np.zeros(n,dtype=bool);short=np.zeros(n,dtype=int);full=np.zeros(n,dtype=bool)
cnt=0
for j,x in enumerate(old_rows):
 refA[j,:x['k']]=[v=='Y'for v in x['g']]
 anchors[j]=(x['R']=='N');cnt+=x['R']!=None;short[j]=x['chars'].index(min(x['chars']));full[j]=x['all5']
assert cnt==137
hit=refA[ix,pick]
known=refA[:,0];minL=refA[ix,short];nY=refA.any(axis=1).sum()
assert int(known.sum())==44 and int(minL.sum())==47 and int(hit[-1].sum())==45 and int(nY)==75
def span(v):return [int(v[:W].min()),int(v[:W].max())]
def bits(v):return int(np.count_nonzero(v))
def summarize(v):return dict(range=span(v),t1=int(v[-1]))
def compare(base):
 gain=(hit&~base).sum(axis=1);loss=(base&~hit).sum(axis=1)
 exact=np.array([20*sum(math.comb(a+b,k)for k in range(a,a+b+1))<=2**(a+b) for a,b in zip(gain.tolist(),loss.tolist())])
 return (exact&(gain>loss))
p1=compare(known);p2=compare(minL)
tf=hit[:,full].sum(axis=1)>known[full].sum()
def unique(v):
 return len({bytes(p)for p in pick[:W][v[:W]]})
c=hit.sum(axis=1)
fr={}
for cl in ('all','near'):
 xs=matrices['fresh',cl]
 den=math.lcm(*(k for k,*_ in xs))
 net=sum(a.astype('int64')*(den//k)for k,a,*_ in xs)
 tt=len(xs);base=den*tt
 wins=sum(x[1]>0 for x in xs);lost=sum(x[1]<0 for x in xs)
 rate=lambda i:Fraction(int(base+net[i]),int(2*base))
 correct=ref['comparisons']['fresh'][cl]
 assert str(rate(-1))==correct['exact']and wins[-1]==correct['win_topics']and lost[-1]==correct['lose_topics']
 minv=min(net[:W]);maxv=max(net[:W])
 fr[cl]=dict(topics=tt,pairs=sum(x[0]for x in xs),t1=str(rate(-1)),low=str(Fraction(int(base+minv),2*base)),high=str(Fraction(int(base+maxv),2*base)),
    topics_more_wins=summarize(wins),topics_more_losses=summarize(lost),
    never_changes=sum(x[5]for x in xs),forced_wrong_monotone=sum(x[2]for x in xs),forced_right_monotone=sum(x[3]for x in xs),
    per_comparison_upper_T=str((1+sum(Fraction(x[4],x[0])for x in xs)/tt)/2),
    upper_monotone=str(1-sum(Fraction(x[2],x[0])for x in xs)/tt))
 if cl=='near':fresh_ok=(net>0)&(wins>lost)
assert len(old_rows)==138 and bits(full)==88 and bits(hit[:W].any(axis=0))==75-marks['no_Y_for_any_T']
criteria={'prior':unique(p1),'shortest':unique(p2),'both':unique(p1&p2),'both_plus_full':unique(p1&p2&tf),
          'all_including_fresh_same_T':unique(p1&p2&tf&fresh_ok)}
agg=dict(control=dict(H=bits(known),shortest=bits(minL),full_H=bits(known&full),R_N_H=bits(known&anchors)),
   old_138=summarize(c),full_88=summarize(hit[:,full].sum(axis=1)),Y_and_R_N_137=summarize(hit[:,anchors].sum(axis=1)),
   has_Y=int(nY),per_question_T_upper=bits(hit[:W].any(axis=0)),independent_monotone_upper=int(nY)-marks['all_Y_dominated'],
   distinct_decisions=unique(np.ones(W+1,dtype=bool)),distinct_hit_sets=len({bytes(v)for v in hit[:W]}),
   pass_by_unique_chosen=criteria,diagnostics=marks,other=fr)
record('checks/limits.json',dict(lock=sha(R/'checks/lock.json'),inputs=used,results=agg))
print({k:v for k,v in agg.items()if k!='other'});print(fr)

