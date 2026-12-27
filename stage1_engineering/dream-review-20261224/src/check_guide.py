"""Offline structural tests for a native HTML/CSS view and local report links."""
from pathlib import Path
from html.parser import HTMLParser
from collections import Counter
import re,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from source import *
a=HOME/'analysis'/HERE.name
docs=[*HERE.glob('*.md'),*a.glob('*.md')]
edges=set()
def target(source,u):
 assert not re.search(r'^[a-z]+:',u),u
 p=(source.parent/u.split('#')[0]).resolve()
 assert p.is_relative_to(HOME) and p.is_file(),(source,u)
 edges.add((str(source.relative_to(HOME)),str(p.relative_to(HOME))))
for p in docs:
 for v in re.findall(r'\]\(([^)]+)\)',p.read_text()):target(p,v)
class View(HTMLParser):
 def __init__(self):
  super().__init__()
  self.stack=[];self.r={};self.active=None;self.n=Counter()
 def handle_starttag(self,tag,attrs):
  attr=dict(attrs);self.n[tag]+=1
  assert tag not in ('script','iframe','object','embed','link','img') and not any(x.startswith('on')for x in attr)
  if tag=='a':target(HERE/'index.html',attr['href'])
  if tag not in ('input','meta'):self.stack.append(tag)
  if tag=='article':
   assert self.active==None
   self.active=int(attr['data-issue'])
   self.r[self.active]=(attr['class'],[])
  if tag=='li':self.r[self.active][1].append(attr['class'])
  if tag=='input':assert attr==dict(id='only',type='checkbox')
  if tag=='label':assert attr.get('for')=='only'
 def handle_endtag(self,tag):
  assert self.stack.pop()==tag
  if tag=='article':self.active=None
p=View()
text=(HERE/'index.html').read_text()
p.feed(text);p.close()
assert not p.stack and p.n['article']==6 and p.n['input']==1 and p.n['details']==1 and '#only:checked~div .low{display:none}'in text
assert not any(x in text for x in ('http:','https:','_CASES_','_BARS_','url('))
v=json.loads((HERE/'checks/independent.json').read_bytes())['reconstructed']
assert len(p.r)==6 and set(p.r)=={19,36,66,100,135,160}
for i,(color,classes) in p.r.items():
 row=v[str(i)]
 assert (color=='hit')==row['repeated_positive_negative']
 assert len(classes)==row['whole_vote_codes'].index('Y')+1
 assert [j for j,s in enumerate(classes) if 'pick' in s]==[row['direction_codes'].index('+')]
 assert [j for j,s in enumerate(classes)if s.startswith('good')]==[len(classes)-1]
 assert [j for j,s in enumerate(classes)if s.startswith('conflict')]==[a[0]for a in row['local_positive_prior_double_no']]
assert [x for x in ('311','178','290','190','334','194') if x not in text]==[]
assert {x.name for x in docs}=={'REPORT.md','REPLAY.md','DESIGN_BOUNDARY.md','SCOPE.md','INDEX.md','NEXT.md'} and len(edges)>=30,(len(docs),len(edges))
print(store('checks/guide.json',dict(view_sha256=h(text),docs={str(p.relative_to(HOME)):h(p.read_bytes())for p in docs},sources=len(p.r),positions=p.n['li'],counterexample_views=sum(1 for c,_ in p.r.values() if c=='hit'),links=sorted(edges),ok=True,scope='static links, semantic structure and display data only; not a graphical browser test')),len(edges))
