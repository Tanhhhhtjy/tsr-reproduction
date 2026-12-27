"""Check local links, both page views and report tables against the sealed measurements."""
import sys,os,re,json,hashlib
from html.parser import HTMLParser
from pathlib import Path
assert __debug__ and sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
w=Path(__file__).resolve().parents[1];a=w.parents[1]/'analysis'/w.name
d=json.loads((w/'summary.json').read_bytes())['comparisons']
b=json.loads((w/'checks/baseline.json').read_bytes())['measures']
q=json.loads((w/'checks/matched.json').read_bytes())['opinions']['-1']
page=(w/'index.html').read_text()
r=(w/'REPORT.md').read_text()
assert q['union']['opp']==dict(n=47,both=24,joint=dict(match=45,conflict=1,unresolved=1),all_match=45,any_mismatch=1,unresolved_only=1)
class Markup(HTMLParser):
 def __init__(self):
  super().__init__();self.idents=set();self.refs=[];self.links=[];self.rows={}
 def handle_starttag(self,tag,attributes):
  assert tag not in ('script','iframe','img')
  z=dict(attributes)
  if 'id'in z:
   assert z['id']not in self.idents
   self.idents.add(z['id'])
  if tag=='label':self.refs.append(z['for'])
  if 'href'in z:self.links.append(z['href'])
  if tag=='section':self.key=z['id'];self.rows[self.key]=[]
  if tag=='td':self.td=True
  else:self.td=False
 def handle_endtag(self,tag):
  if tag=='td':self.td=False
 def handle_data(self,data):
  if getattr(self,'td',False)and data.isdigit():self.rows[self.key].append(int(data))
p=Markup();p.feed(page);p.close()
assert p.idents==set(['one','two','H','B']) and sorted(p.refs)==['one','two']
nlinks=0
for path in [w/'REPORT.md',w/'REPLAY.md',w/'index.html',*sorted(a.glob('*.md'))]:
 for s in (re.findall(r'\]\(([^)]+)\)',path.read_text()) if path.suffix=='.md' else p.links):
  dest=(path.parent/s).resolve();assert dest.exists() and dest.is_relative_to(w.parents[1]),(path,s)
  nlinks+=1
headers=['reverse','forward','open']
for k,key in zip(['H','B'],['one','two']):
 assert '#'+key+':checked~#'+k in page
 seg=page.split('<section id="'+k+'">')[1].split('</section>')[0]
 nums=[float(f) for f in re.findall(r'<span[^>]+>([0-9.]+)</span>',seg)]
 values=[]
 for name in ['neg','pos','old','random']:
  vals=b[k]['neg']if name=='old'else d[k]['at_budget'][name]
  v=['%.2f'%vals[t]['value'] for t in headers]
  assert '|'+('|'.join(v))+'|'in r,v;values+=list(map(float,v))
 assert nums==values
 cells=q['counts'][k]
 tab=[]
 for key in ['YN','NY','NN','YY','other']:
  t=[sum(row[s] for e,row in cells.items()if 'U'in e)if key=='other'else cells[key][s]for s in headers]
  assert '|'+(' / '.join(map(str,t)))+'|'in r
  tab.extend([sum(t)]+t)
 assert p.rows[k]==tab and sum(tab[0::4])==139
 for z in [d[k]['base'],d[k]['same_origin_grade_length_sign']]:
  vals=['%.2f%%'%(100*z[f]['auc']['value'])for f in ('pos','neg')]
  assert '|'.join(vals) in r,vals
assert '45 / 47'in page and '45/47'in r
print('presentation verified',nlinks,'links, 24 bar segments, 10 cross-table rows, both views and AUC')
