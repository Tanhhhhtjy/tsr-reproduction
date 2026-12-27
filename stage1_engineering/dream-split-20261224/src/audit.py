import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""Independent format grammar, solver and isolation. No natural answers displayed."""
from readout import tests
import itertools,re,importlib.metadata
def verify(v):
 assert set(v)=={'Count','Color'}
 m=re.fullmatch(r'Count: There were (\d{3}) ([a-z]+)\. Then (\d{3}) more arrived\. How many are there now\?',v['Count'])
 op='addition' if m else 'subtraction'
 if not m:m=re.fullmatch(r'Count: A store had (\d{3}) ([a-z]+)\. It sold (\d{3}) of them\. How many are left\?',v['Count'])
 assert m and m[2] in 'postcards notebooks oranges apples tickets pencils bookmarks folders stickers stamps boxes marbles pins badges magnets cards'.split()
 n=int(m[1])+int(m[3])*(1 if op=='addition' else -1)
 line=v['Color']
 if 'On the chart' in line:
  rule='lookup'
  m=re.fullmatch(r'Color: On the chart, ([a-zA-Z, ]+)\. What color does ([a-zA-Z]+) use\?',line)
  assert m
  table=dict(u.split(' uses ')for u in m[1].split(', '))
  assert len(table)==4 and set(table)<=set('Pine Elm Oak Birch Maple Ash Willow Cedar Palm Rose Daisy Iris Clover Moss Sage Hazel'.split())
  name=table[m[2]]
 else:
  rule='band'
  m=re.fullmatch(r'Color: Use this point chart: ([0-9a-z, ]+)\. What color goes with (\d+) points\?',line)
  table={}
  assert m and len(m[1].split(', '))==4
  for z in m[1].split(', '):
   t=re.fullmatch(r'(\d+) to (\d+) means ([a-z]+)',z)
   for j in range(int(t[1]),int(t[2])+1):
    assert j not in table
    table[j]=t[3]
  assert len(table)==100 and min(table)==0 and max(table)==99
  name=table[int(m[2])]
 assert set(table.values()) in [set('blue pink gold gray'.split()),set('green black brown white'.split())]
 assert 100<=n<=999
 return dict(Count=str(n),Color=name),op,rule
def historical():
 physical={digest(canon(r['tokens'])) for r in old(X,'inputs/layouts.json')}|{digest(canon(r['ids']))for r in old(C,'inputs/instrument.json')}
 for k,v in [(U,'A'),(U,'B'),(Y,'D')]:
  for r in old(k,'inputs/'+v+'.json').values():physical.update(r['physical'])
 for r in old(E/'dream-query-20261222','inputs/sequences.json').values():physical.add(digest(canon(r['ids'])))
 qold=set()
 for g,v in [('draft-20261215','jobs'),('check-20261215','notes'),('check-20261215','answers'),('disagreement-20261216','scratch'),('disagreement-20261216','scratchF'),('disagreement-20261216','verify'),('disagreement-20261216','verifyF'),('fresh-20261216','questions')]:
  for x in old(E/('dream-'+g),'inputs/'+v+'.json'):qold.add(digest(x['q'].strip()))
 return physical,qold
def run():
 env();plan();tests()
 old(W,'../../analysis/dream-review-20261224/NEXT.md',False)
 old(W,'checks/design.json');old(Y,'summary.json')
 assets=check_assets()
 assert all(importlib.metadata.version(k)==v for k,v in assets['versions'].items())
 tok=loadtok()
 template=read('inputs/template.json');sysmsg=old(C,'inputs/design.json')['system'];assert template['system']==sysmsg
 assert template['instruction']=='Solve the items independently. You may show one short line of work per item. End with the results in the order asked, one per line as shown below. Replace the brackets with the value only.'
 assert template['layout']=={'Color':'Color = [word]','Count':'Count = [number]'}
 data=read('private/cross.json');jobs=read('inputs/jobs.json')
 assert len(data)==len({row['source'] for row in data})==32 and len(jobs)==256
 eligible=collections.Counter();sg=collections.Counter()
 def valid(keys,l,key):
  text=template['instruction']+'\n'+'\n'.join(template['layout'][k] for k in keys)+'\n\n'+'\n'.join(l[k]for k in keys)
  inp='<|system|>\n'+sysmsg+'<|end_of_text|>\n<|user|>\n'+text+'<|end_of_text|>\n<|assistant|>\n'
  code=[128000]+tok.encode(inp,add_special_tokens=False)
  assert jobs[key]==dict(ids=code,cap=64*len(keys))and digest(canon(code))==key and len(code)+jobs[key]['cap']<=512
  assert all(m not in text for m in ['<|','|>','\x00'])
  assert digest(text.strip())not in qold and key not in physical
  eligible[key]+=1
 physical,qold=historical()
 for row in data:
  cc=row['candidates'];order=row['order']
  sg['/'.join((row['op'],row['rule'],order[0]))]+=1
  assert len(cc)==4 and sorted(order)==['Color','Count']
  strings=['\n'.join(k+' = '+u[k]for k in order) for u in cc]
  assert len(set(strings))==4 and len(set(map(len,strings)))==1 and len(set(len(tok.encode(u))for u in strings))==1
  assert all(sorted(collections.Counter(v[z]for v in cc).values())==[2,2]for z in order)
  sols=[]
  for world in row['worlds']:
   l=world['lines']
   sol,op,rule=verify(l)
   assert op==row['op']and rule==row['rule'] and world['truth']==sol==cc[world['index']]
   sols.append(world['index'])
   valid(order,l,world['combined'])
   for z in order:valid([z],l,world['split'][z])
  assert sorted(sols)==list(range(4))
  for a,b in itertools.combinations(row['worlds'],2):
   assert [a['lines'][x]==b['lines'][x]for x in order]==[a['truth'][x]==b['truth'][x]for x in order]==[a['split'][x]==b['split'][x]for x in order]
 assert len(sg)==8 and set(sg.values())=={4}
 assert set(jobs)==set(eligible)and all(eligible[k]==(128//v['cap'])for k,v in jobs.items())
 assert sum(t['cap'] for t in jobs.values())==24576
 out=dict(ok=True,scope='fixed literal grammar and numeric slots only; safety allowlist, no imported free text',n=32,views=128,per_cell=dict(sg),references=sum(eligible.values()),unique=len(jobs),avoided=128,overlap=0,legacy_layouts=len(physical),legacy_prompts=len(qold),tokens=sum(len(v['ids'])for v in jobs.values()),capacity=max(len(v['ids'])+v['cap']for v in jobs.values()),bound=pins,versions=assets['versions'])
 save('checks/assets.json',assets)
 print(save('checks/preflight.json',out),{k:v for k,v in out.items()if k not in ('bound','versions')})
if __name__=='__main__':run()
