from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
pin_layout='930adda9f3a180ad30ec8021cefbecdcc0da858df5c1a2962d00286c7ca45e4d'
arms=['HH','HT','TH','TT']
def contrasts(v):
 hh,ht,th,tt=v
 # d0,d1 change origins at slots where openings differ, s0,s1 at matched slots.
 s0,s1=ht-hh,tt-th
 d0,d1=th-hh,tt-ht
 assert (s0+s1)+(d0+d1)==2*(tt-hh)
 return dict(zip(arms,v))|dict(s0=s0,s1=s1,d0=d0,d1=d1,s=(s0+s1)/2,d=(d0+d1)/2,total=tt-hh,interaction=s1-s0,
    HTminusTH=ht-th,HTminusTT=ht-tt,THminusTT=th-tt,HTminusHH=ht-hh,THminusHH=th-hh)
def intervals(vals):
 v=[contrasts(x)for x in vals]
 return {k:[min(z[k] for z in v),max(z[k]for z in v)] for k in v[0]}
def calibrate(row,grades):
 known={k for k,v in grades.items()if v=='YY'}
 paths=row['worlds']
 info={};important={};tag={};status={}
 for obj in ('coverage','selected'):
  needed=set()
  tags={};chosen={}
  for a in arms:
   use=set(paths[a]['legal'] if obj=='coverage' else ([paths[a]['pick']]if paths[a]['pick'] else []))
   hit=int(bool(use&known));gap={}if hit else use-set(grades)
   gap=set(gap)
   if a in ['HH','TT']:assert not gap
   if gap:assert not needed&gap
   needed|=gap
   chosen[a]=[hit] if not gap else [0,1]
   tags[a]='?' if gap else str(hit)
  opts=list(itertools.product(*(chosen[k] for k in arms)))
  info[obj]=intervals(opts)
  important[obj]=sorted(needed);status[obj]=''.join(tags[a]for a in arms)
  tag[obj]=tags['HH']+tags['TT']
 assert not set(important['coverage']+important['selected'])&set(grades)
 info['eligible']=intervals([[paths[w]['cost']['eligible']for w in arms]])
 return dict(n=sum(row['same']),kind=row['kind'],ranges=info,labels=tag,code=status,required=important,cost={w:paths[w]['cost']for w in arms})
def aggregate(cases):
 out={'n':len(cases),'diff':{},'needs':{},'cost':{},'dominance':{},'same':dict(Counter(r['n']for r in cases))}
 for obj in ('coverage','selected','eligible'):
  rows=[r['ranges'][obj] for r in cases]
  d={k:[sum(row[k][b]for row in rows)for b in range(2)]for k in rows[0]}
  out[obj]=d
  out['diff'][obj]={k:dict(strict_plus=sum(row[k][0]>0 for row in rows),strict_minus=sum(row[k][1]<0 for row in rows),
         same=sum(row[k][0]==row[k][1]==0 for row in rows),unsure=sum(row[k][0]<=0<=row[k][1] and row[k][0]!=row[k][1]for row in rows))
     for k in ['s','d','s0','s1','d0','d1','total']}
  for j in (0,1):
   assert d['s'][j]+d['d'][1-j]==d['total'][0]==d['total'][1]
  out['dominance'][obj]={k:dict(definite=d[k][0]>max(d['HH'][1],d['TT'][1]),possible=d[k][1]>max(d['HH'][1],d['TT'][1])) for k in ('HT','TH')}
 for w in arms:
  out['cost'][w]=dict(sum((Counter(r['cost'][w])for r in cases),Counter()))
 for obj in ('coverage','selected','both'):
  need=[set(r['required']['coverage']+r['required']['selected'] if obj=='both'else r['required'][obj])for r in cases]
  n=sum(map(len,need));assert len(set().union(*need))==n
  out['needs'][obj]=dict(roots=sum(bool(u)for u in need),papers=n,judgments=n*2)
 return out
if __name__=='__main__':
 plan=dct(record(R/'checks/layout.json',pin_layout))
 ratings=past('fresh','run/votes');items=past('fresh','run/questions-measured')
 labels={v['root']:v for v in items}
 cases={}
 safe=set()
 for s,row in sorted(plan['roots'].items()):
  allkeys=set(k for a in ('HH','TT')for k in row['worlds'][a]['legal'])
  grades={k:''.join(ratings[k])for k in allkeys if k in ratings}
  assert not set(grades)&safe and all('X'not in q for q in grades.values());safe|=set(grades)
  v=calibrate(row,grades);cases[s]=v
  assert labels[s]['joint']==v['labels']['coverage'] and labels[s]['preferred']==v['labels']['selected']
 assert len(safe)==2942 and len(cases)==459
 r=list(cases.values())
 b=aggregate(r)
 assert b['coverage']['HH']==[311]*2 and b['coverage']['TT']==[290]*2 and b['selected']['HH']==[178]*2 and b['selected']['TT']==[190]*2
 by=lambda f:{k:aggregate([z for z in r if f(z)==k])for k in sorted(set(map(f,r)))}
 body=dict(all=b,by_cover=by(lambda v:v['labels']['coverage']),by_pick=by(lambda v:v['labels']['selected']),by_kind=by(lambda v:v['kind']),by_same=by(lambda v:v['n']))
 u=write('checks/roots.json',dict(plan=pin_layout,program=sha(Path(__file__)),parents=pins,records=cases))
 print(u);print(write('summary.json',dict(by=body,layout=pin_layout,rows=u,meaning='eight agreeing tokens only, stored outputs, no new inference',new_votes=0)))
