from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from factor import *
record(G/'SELECTED.md','ec41284785aacd1df8dfda5cbca922bce4805a5f231d36627cd7aacbe0b7d427')
layouts=dct(record(R/'checks/layout.json',pin_layout))['roots']
v=past('fresh','run/votes')
tab={k['key']:k for k in past('fresh','run/slots') if k['root']in layouts}
scores={k['key']:k['score'] for k in past('fresh','run/scores') if k['root']in layouts}
def pv(u,w):return sum(math.comb(u+w,i)for i in range(u,u+w+1))/2**(u+w)
def tag(i):
 if not i:return 'none'
 return ''.join(v.get(i,['?']))
def cmp(row,l,r):
 x,y=row['worlds'][l],row['worlds'][r]
 ki,kj=x['pick'],y['pick']
 i=x['slots'].index(ki) if ki else None
 j=y['slots'].index(kj) if kj else None
 both=bool(ki and kj)
 lengths=[tab[k]['chars']if k else None for k in (ki,kj)]
 if ki==kj:label='unchanged'
 elif not both:label='missing'
 elif i==j:label='same' if row['same'][i] else 'other'
 elif y['slots'][i] not in y['legal'] or x['slots'][j]not in x['legal']:label='eligibility'
 else:label='rank'
 if label=='same':assert tab[ki]['arm']!=tab[kj]['arm']
 if (l,r)in [('HH','HT'),('TH','TT')]:assert label!='other'
 return dict(label=label,prior=tag(ki),post=tag(kj),indices=[i,j],same_text=ki==kj,both_full=bool(both and scores[ki]==scores[kj]==5),
   same_score=bool(both and scores[ki]==scores[kj]),chars=(lengths[1]-lengths[0])if both else None,
   prior_missing=not ki,post_missing=not kj)
def diff(z):
 prior,post=z['prior'],z['post']
 if z['same_text']:return (0,0)
 assert '?' not in {prior} or post!='?'
 lo=(post=='YY')-(prior in ('YY','?'));hi=(post in ('YY','?'))-(prior=='YY')
 return lo,hi
def count(items):
 ran=[diff(t) for t in items];ds=[t['chars']for t in items if t['chars']!=None]
 val={'n':len(items),'unknown':sum('?'in (r['prior'],r['post'])for r in items),'lengths':len(ds),'sum_length':sum(ds),'mean_length':sum(ds)/len(ds) if ds else None,
  'post_longer':sum(d>0 for d in ds),'post_equal':ds.count(0),'same_score':sum(t['same_score']for t in items),'both_full':sum(t['both_full']for t in items),
  'from_nn':sum((t['prior'],t['post'])==('NN','YY')for t in items),'to_nn':sum((t['prior'],t['post'])==('YY','NN')for t in items),
  'before':sum(t['prior']=='YY'for t in items),'after':sum(t['post']=='YY'for t in items)}
 for x,k in enumerate(('low','high')):
  g=sum(z[x]>0 for z in ran);l=sum(z[x]<0 for z in ran)
  val[k]=dict(gain=g,loss=l,net=g-l,p=pv(g,l))
 return val
rows={}
for s,row in layouts.items():
 d={}
 for a,b in [('HH','HT'),('TH','TT'),('HH','TT'),('HH','TH'),('TT','HT'),('TT','TH')]:
  d[a+b]=cmp(row,a,b)
 rows[s]=d
root={}
for tag0 in ['HHHT','THTT','HHTT','HHTH','TTHT','TTTH']:
 items=[v[tag0]for v in rows.values()]
 stats=dict(all=count(items))
 for name in ['same','other','rank','eligibility','missing','unchanged']:
  sub=[t for t in items if t['label']==name]
  stats[name]=count(sub)
  stats[name+'_full']=count([t for t in sub if t['both_full']])
  if name in ('same','other'):
   stats[name+'_notlonger']=count([t for t in sub if t['chars']<=0])
   stats[name+'_longer']=count([t for t in sub if t['chars']>0])
 stats['any_move']=count([t for t in items if t['label'] in ('rank','eligibility')])
 root[tag0]=stats
combo={}
for name in ('all','same','rank','eligibility','missing','reroute'):
 grouped={}
 for s,r in rows.items():
  items=[r['HHHT'],r['THTT']]
  sub=[t for t in items if t['label']==name or name=='all' or name=='reroute' and t['label']in ('rank','missing','eligibility')]
  # HT and TH use disjoint sets, and the two endpoints are fixed.
  lo,hi=[.5*sum(diff(t)[x]for t in sub) for x in range(2)]
  grouped[s]=(len(sub),lo,hi)
 combo[name]=dict(counts=dict(Counter(t[0] for t in grouped.values())),n=sum(k>0 for k,a,b in grouped.values()),
     positive=sum(a>0 for k,a,b in grouped.values()),negative=sum(b<0 for k,a,b in grouped.values()),
     fraction=[sum(v[i]for v in grouped.values()) for i in (1,2)])
both={t:all(root[k+t]['all']['high']['p']<=.05 for k in ('HH','TT'))for t in ('HT','TH')}
print(write('checks/selected.json',dict(roots=rows,summary=root,grouped=combo,both_possible=both,pins=pins,program=sha(Path(__file__)))))
