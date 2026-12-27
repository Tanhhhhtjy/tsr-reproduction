from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
x=dct(R/'checks/matched.json');e=dct(R/'checks/endpoints.json')
assert sha(R/'summary.json')=='8c27b03b7e541109528f2fffacbace89a9a2dd9d0496adeea2cffe17eacc055e'
mm=past('fresh','run/questions-measured'); holder={j['root']:j['b']for j in mm}
raw=past('fresh','run/votes');mark={v['root']:v for v in past('peer','checks/marks')if v['arm']=='fresh_b'}
p=x['public']['pairs'];b=e['public']
def two(zz,func):
 h=sum(func(i)for i,j in zz);l=sum(func(j)for i,j in zz)
 return [h,l,h-l]
def across(key,maxlen=None):
 groups=defaultdict(list);meta=x[key]['metadata'];d=e[key]
 for pair in x[key]['pairs']:
  for i in pair:
   v=meta[i];groups[v['kind'],v['m']].append(i)
 output=F(0);n=weights=0
 for label,ll in sorted(groups.items()):
  plus=tot=0
  for i,j in itertools.combinations(ll,2):
   s=F(meta[i]['score'])-F(meta[j]['score'])
   if not s or (maxlen is not None and abs(F(meta[i]['length'])-F(meta[j]['length']))>maxlen):continue
   plus+=(1 if s>0 else -1)*(d[i]['y']-d[j]['y']);tot+=1
  if tot:
   output+=F(len(ll)*plus,2*tot);weights+=len(ll)//2;n+=tot
 return dict(stratum_pairs=weights,contrasts=n,weighted_count=float(output),gap=float(output/weights),fraction=str(output/weights))
def anytop(i):return any(raw.get(v['key'])==['Y','Y']for v in mark[i]['top'])
def comp(pp):
 have=[(h,l)for h,l in pp if b[h]['T_any']and b[l]['T_any']]
 proven=[(h,l)for h,l in pp if anytop(h) and anytop(l)]
 mm={k:two(pp,lambda i:b[i][k])for k in ('T_any','missed_T','y','B_N','head','H_any','B_uncertain','original','other_exist')}
 assert all(s-t==r for s,t,r in zip(mm['T_any'],mm['missed_T'],mm['y']))
 assert all(not b[i]['y']or anytop(i)for i in itertools.chain.from_iterable(pp))
 uu=two(pp,anytop);upper=two(pp,lambda i: b[i]['y']or b[i]['B_uncertain'])
 a={}
 for h0 in [0,1]:
  def item(i,k):return b[i]['H_any']==h0 and (b[i][k] if k else True)
  a[str(h0)]={k:two(pp,lambda i:item(i,k))for k in ['','y','T_any','original','missed_T']}
 return dict(count=len(pp),main=mm,has_read_top=uu,both_T_ever=[len(have),two(have,lambda i:b[i]['y'])],both_T_top=[len(proven),two(proven,lambda i:b[i]['y'])],by_H=a,unanimity_relaxed=upper,interval_unresolved=[mm['y'][0]-upper[1],upper[0]-mm['y'][1]])
def readers():
 y=past('fresh','private/q1-map');used=Counter();results=[]
 for name,v in y.items():
  chosen={i for i,j in v.values()if i in holder and holder[i]['choice'] and holder[i]['choice']['key']==j}
  used.update(chosen)
  if chosen:
   t=[(a,c)for a,c in p if not {a,c}&chosen]
   results.append((len(t),two(t,lambda i:b[i]['y'])))
 assert len(used)==450 and set(used.values())=={2}
 return dict(seats=len(results),min_kept=min(j for j,k in results),max_kept=max(j for j,k in results),min_diff=min(k[2] for j,k in results),max_diff=max(k[2]for j,k in results))
def linked():
 m=x['linked'];d=e['linked'];bypast={}
 for origin in ['all','M0','Mi']:
  pp=[(h,l)for h,l in m['pairs']if origin in ('all',m['metadata'][h]['kind'])]
  u={k:two(pp,lambda i:d[i][k]) for k in ('H_win','B_win','H_usable','y','reverse_any','strong_possible_known','R_good','R_bad','H','B')}
  for who in ['H','B']:
   u[who+'_with_N']=two(pp,lambda i:d[i][who] and d[i]['R_bad'])
  bypast[origin]=u
 return bypast
z=dict(public={k:comp([(i,j)for i,j in p if k in ('all',x['public']['metadata'][i]['kind'])])for k in ('all','plan','concept','creative')},linked=linked(),reader_removals=readers(),
 all_contrasts={k:[across(k),across(k,100)]for k in x},bindings=pins,spec=sha(G/'SENSITIVITY.md'),code=sha(Path(__file__)))
print(write('checks/stress.json',z));print(z['public']['all']);print(z['reader_removals']);print(z['all_contrasts'])
