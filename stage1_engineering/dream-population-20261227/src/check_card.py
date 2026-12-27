from html.parser import HTMLParser
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
class Verify(HTMLParser):
 def __init__(self):
  super().__init__();self.focus=None;self.articles={};self.tags=[];self.labels=[];self.td=False
 def handle_starttag(self,tag,at):
  at=dict(at)
  assert tag not in ('script','img','video','iframe','embed','link')and all(not k.startswith('on') for k in at)
  if tag=='input':
   assert at['type']=='radio';self.tags.append(at['id'])
  if tag=='label':self.labels.append(at['for'])
  if tag=='article':
   assert not self.focus
   self.focus=at['id'];self.articles[self.focus]=dict(td=[],text=[])
  if tag=='td':self.td=True
 def handle_endtag(self,tag):
  if tag=='article':self.focus=None
  if tag=='td':self.td=False
 def handle_data(self,data):
  if self.focus:
   self.articles[self.focus]['text'].append(data)
   if self.td:self.articles[self.focus]['td'].append(int(data))
u=prior('summary.json');v=prior('checks/sensitivity.json')
p=R/'index.html';html=p.read_text();o=Verify();o.feed(html);o.close()
assert o.tags==o.labels==['all','added','rule','free'] and len(o.articles)==4
style=html.split('<style>')[1].split('</style>')[0]
expect=re.findall(r'#(all|added):checked~#(rule|free):checked~#([a-z_\-]+)',style)
assert len(expect)==4 and 'article{display:none'in style and '{display:block}'in style
assert len(set((x[0],x[1])for x in expect))==4
for k,j,item in expect:
 m='review_rule'if j=='rule'else'all_uncertain_free'
 assert item==k+'-'+m and 'id="'+k+'"' in html and html.index('id="'+k+'"')<html.index('id="'+j+'"')<html.index('id="'+item+'"')
 t=o.articles[item];stripped=''.join(t['text'])
 d=u['domains'][k];x=v['data'][k][m]['HB']
 assert t['td']==[x['cross'][i+y]for i in '+-?'for y in '+-?']
 N=d['population']['positions'];n=d['population']['sampled']
 assert str(d[m]['joint_best']['sample_only'][1])+'/'+str(n)in stripped
 for name in set(d[m])-{'single_best'}:
  a,b=d[m][name]['design']['free']['400']
  assert f'{a:,}–{b:,} / {N:,}'in stripped
assert not re.search(r'https?:|[a-f\d]{64}',html)
print(save('checks/view.json',dict(passed=True,views=4,endpoints=20,cells=36,static_only=True,browser=False,html=sha(p),checker=sha(Path(__file__)),renderer=sha(R/'src/card.py'))))
