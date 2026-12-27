"""Sequential event sweep with original vote table. No scored rows, state matrix or BLAS."""
import sys, math, itertools
from pathlib import Path
from fractions import Fraction
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan()
pin='84cc8f58494c8b2f6c8c65c75c0dd2d8bffb2ee38653ab636052f082ec95f6a4'
check(R/'checks/lock.json',pin)
lock=get('checks/lock.json')
for p,h in lock['files'].items():check(P/p,h)
check(R/'checks/legacy-order.json',lock['legacy'])
ev=get('checks/events.json');V=ties('checks/vote-rows')
assert len({x['i'] for x in V})==len(V)
data=load_strengths()
comparisons=ev['comparisons']
dom=defaultdict(set);st=[];edges={};never=set();blocked={};measure=Counter()
for idx,x in enumerate(comparisons):
 i=x['root'];keys=sorted(data[i]['rows']);a=keys[x['i']];b=keys[x['j']]
 assert (i,a,b)not in edges
 edges[i,a,b]=idx,1;edges[i,b,a]=idx,-1
 st.append(x['near_infinity_T'])
 t=x['thresholds']
 d=next((z for z in (-1,1) if t==[[z,0]]*4),0)
 if d:dom[i].add(a if d==-1 else b)
 blocked[idx]=d
 if not x['points']:never.add(idx)
 if data[i]['tag']=='old':
  measure['old_pairs']+=1;measure['old_pairs_always_strict']+=bool(d);measure['old_pairs_unchanged_T']+=idx in never
lst=[];arb=[];lookup=[[],[]]
for g in V:
 k=g['key'];i=g['i'];a=g['g'];n=len(k);m=g['slot']
 assert len(a)==n==len(m)==len(set(k))==g['k'] and sorted(set(m))==m and g['prior']==a[0]
 if g['role']=='old':
  lst.append(g);assert set(a)<={'Y','U','N'}
  if i in data:
   assert set(k)==set(data[i]['rows'])
   arb.append([(edges[i,k[j],k[t]] if j!=t else None)for j in range(n)for t in range(n)])
   measure['measured']+=1
  else:
   assert len(set(a))==1
   arb.append(None);measure['constant_omitted']+=1
 else:
  assert g['role']=='fresh'
  assert set(k[j]for j in range(n)if a[j]in ('Y','N'))==set(data[i]['rows'])
  measure['fresh_previously_unread']+=a.count('unread');measure['fresh_unresolved']+=a.count('U')
  for q in (0,1):
   ps=[edges[i,k[j],k[t]]for j,t in itertools.permutations(range(n),2)if a[j]=='Y'and a[t]=='N'and (not q or abs(g['chars'][j]-g['chars'][t])<=100)]
   if ps:lookup[q].append(ps)
assert len(lst)==138 and len(lookup[0])==115 and len(lookup[1])==41
N=set(range(138));has={j for j,g in enumerate(lst)if 'Y'in g['g']}
full={j for j,g in enumerate(lst)if g['all5']}
right={j for j,g in enumerate(lst)if g['R']=='N'}
assert len(full)==88 and sum(g['R'] is not None for g in lst)==137
orig={j for j,g in enumerate(lst)if g['prior']=='Y'}
short={j for j,g in enumerate(lst)if min(zip(g['chars'],g['slot'],g['g']))[-1]=='Y'}
def paired(t,b):
 p=len(t-b);q=len(b-t)
 return p,q,Fraction(sum(math.comb(p+q,v)for v in range(q+1)),1<<(p+q))
def calc(sign):
 hits=set();vec=[]
 for j,(g,kv)in enumerate(zip(lst,arb)):
  k=0
  if kv:
   n=g['k']
   for a in range(1,n):
    e,h=kv[a*n+k]
    if h*sign[e]>0:k=a
  if g['g'][k]=='Y':hits.add(j)
  vec.append(k)
 vals=[]
 for qs in lookup:
  topic=[]
  for ps in qs:
   c=sum(h*sign[z] for z,h in ps)
   topic.append(Fraction(c+len(ps),2*len(ps)))
  vals.append((sum(topic)/len(qs),sum(t>Fraction(1,2)for t in topic),sum(t<Fraction(1,2)for t in topic)))
 return bytes(vec),frozenset(hits),vals
results=[calc(st)];seen=defaultdict(list)
for idx,cut in enumerate(ev['cuts']):
 tmp={e:st[e]for e in cut['pairs']}
 for e,s in tmp.items():
  assert s!=0
  seen[e].append(idx);st[e]=0
 results.append(calc(st))
 for e,s in tmp.items():st[e]=-s
 results.append(calc(st))
assert all(x['points']==seen[j]for j,x in enumerate(comparisons))
t1=calc(get('checks/legacy-order.json'));assert len(results)==961 and t1 in results
selects={a for a,b,c in results};sets={b for a,b,c in results}
always=N.intersection(*sets);ever=set().union(*sets)
assert ever<=has
dominators=set();forced=Counter()
for j,(g,kv)in enumerate(zip(lst,arb)):
 if kv is None:continue
 i=g['i'];d=dom[i];w={c[j]for c in selects};hs={g['g'][h]for h in w}
 ys={k for k,t in zip(g['key'],g['g'])if t=='Y'}
 assert not d.intersection(g['key'][h]for h in w)
 measure['ruled_out']+=len(d);measure['can_reach']+=len(w)
 measure['variable_success']+=int('Y'in hs and len(hs)>1)
 measure['variable_grade']+=int(len(hs)>1)
 measure['variable_choice']+=int(len(w)>1)
 one=(len(d)==len(g['key'])-1)
 measure['strict_at_top']+=one
 if ys:
  measure['has_Y_measured']+=1;measure['no_Y_for_any_T']+=int('Y'not in hs)
  if ys<=d:dominators.add(j)
  measure['wrong_strict_at_top']+=int(one and 'Y'not in hs)
  if j not in ever:
   forced['H_Y']+=j in orig;forced['shortest_Y']+=j in short;forced['R_N']+=j in right
measure['all_Y_dominated']=len(dominators)
assert dominators<=has-ever
passsets=[set()for _ in range(5)]
def passes(a):
 p,l,r=a
 return p>l and r<=Fraction(1,20)
for vec,hits,vals in results:
 a=passes(paired(hits,orig));b=passes(paired(hits,short))
 c=len(hits&full)>len(orig&full);p,w,l=vals[1]
 for j,x in enumerate((a,b,a and b,a and b and c,a and b and c and w>l and p>Fraction(1,2))):
  if x:passsets[j].add(vec)
def summ(fn):
 v=[fn(row)for row in results];return {'range':[min(v),max(v)],'t1':fn(t1)}
fresh={}
for u,name in enumerate(('all','near')):
 z=lookup[u]
 scores={k[2][u][0]for k in results}
 terms=[(e,h) for ps in z for e,h in ps]
 def peak(e,s):
  if e in never:return Fraction(1+s*st[e],2)
  return Fraction(1)
 fresh[name]=dict(topics=len(z),pairs=len(terms),t1=str(t1[2][u][0]),low=str(min(scores)),high=str(max(scores)),
    topics_more_wins=summ(lambda row:row[2][u][1]),topics_more_losses=summ(lambda row:row[2][u][2]),
    never_changes=sum(e in never for e,h in terms),forced_wrong_monotone=sum(h*blocked[e]<0 for e,h in terms),forced_right_monotone=sum(h*blocked[e]>0 for e,h in terms),
    per_comparison_upper_T=str(sum(sum(peak(e,h)for e,h in ps)/len(ps) for ps in z)/len(z)),
    upper_monotone=str(sum(Fraction(sum(h*blocked[e]>=0 for e,h in ps),len(ps))for ps in z)/len(z)))
aggregate=dict(control=dict(H=len(orig),shortest=len(short),full_H=len(orig&full),R_N_H=len(orig&right)),
   old_138=summ(lambda k:len(k[1])),full_88=summ(lambda k:len(k[1]&full)),Y_and_R_N_137=summ(lambda k:len(k[1]&right)),
   has_Y=len(has),per_question_T_upper=len(ever),independent_monotone_upper=len(has-dominators),distinct_decisions=len(selects),distinct_hit_sets=len(sets),
   pass_by_unique_chosen=dict(zip(['prior','shortest','both','both_plus_full','all_including_fresh_same_T'],map(len,passsets))),
   diagnostics=dict(measure),other=fresh)
def details(base):
 top=max(map(len,sets));a=[paired(t,base)for t in sets]
 return dict(minimum_nominal_p=float(min(k[-1]for k in a)),high_mark=[{'gain':p,'loss':l,'nominal_p':float(x)}for p,l,x in sorted(set(a))if p-l+len(base)==top],
             ceiling_minus_baseline=top-len(base),baseline_success_in_unreachable=len(base-ever),baseline_count=len(base))
detail=dict(always=len(always),possible_only_some=len(ever-always),good_unreachable=len(has-ever),strictly_dominated=len(dominators),unavailable=len(N-has),union_baselines_not_reached=forced,
            against={k:details(b)for k,b in [('H',orig),('shortest',short),('original_T1',t1[1])]},
            extra_tally=dict(supported_ends_before=len(has&right),supported_ends_unreachable=len((has-ever)&right),strict_dominated_with_R=len(dominators&right)))
test=get('checks/limits.json')
assert aggregate==test['results'],[k for k in aggregate if aggregate[k]!=test['results'][k]]
record('checks/recount.json',dict(verified=True,method='individual slot tournament over sequential reversals from cut incidences, original counts, exact rational signs',recomputed=aggregate,components=detail,other_inputs=used,limits=sha(R/'checks/limits.json'),source=sha(Path(__file__))))
print('agreed_all',len(results),len(sets),detail)
