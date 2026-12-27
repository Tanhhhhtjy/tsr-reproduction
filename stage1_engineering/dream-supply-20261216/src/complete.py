"""Validate local reports and register an immutable reproducibility manifest."""
from pathlib import Path
from html.parser import HTMLParser
import sys,json,hashlib,os,re,datetime
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
is_g='supply' in R.name
class Verify(HTMLParser):
 def __init__(self):
  super().__init__();self.tabs=[];self.panels=[];self.links=[];self.open_details=0;self.num_details=0;self.rows=0;self.content=[]
 def handle_starttag(self,tag,attrs):
  d=dict(attrs);assert tag not in ('script','object','iframe','form','video','audio')
  if tag=='a':self.links.append(d['href'])
  if tag=='input':self.tabs.append(d['id'])
  if tag=='article':self.panels.append(d.get('class',''))
  if tag=='details':self.open_details+=1;self.num_details+=1
  if tag=='tr':self.rows+=1
  assert not any(x.startswith('on') for x in d)
 def handle_endtag(self,tag):
  if tag=='details':self.open_details-=1
 def handle_data(self,t):self.content.append(t)
def check():
 lock=read(R/'freeze.json');assert lock['sha256']==hfile(R/'protocol.json')
 q=read(R/'summary.json');assert q['frozen' if is_g else 'protocol']==lock['sha256']
 i=read(R/'checks/independent.json')
 assert i['ok' if is_g else 'passed'] and i['summary' if is_g else 'primary']==hfile(R/'summary.json')
 tests=Verify();doc=(R/'index.html').read_text();tests.feed(doc);tests.close()
 assert tests.open_details==0 and tests.rows>=4
 assert all(('://' not in x and (R/x).is_file()) for x in tests.links)
 if is_g:
  assert len(tests.tabs)==len(set(tests.tabs))==len(tests.panels)==5
  assert all('#'+a+':checked ~ .'+b in doc for a,b in zip(tests.tabs,tests.panels))
  assert read(R/'checks/reliability.json')['n_seats']==40
 else:
  assert tests.num_details>=2
  assert read(R/'checks/lease-audit.json')['seconds']==q['gpu_seconds']
 assert not re.search(r'\b(nan|infinity|undefined)\b',doc,re.I)
 for fn in ['REPORT.md','REPLAY.md']:
  text=(R/fn).read_text()
  for to in re.findall(r'\]\(([^)\s]+)\)',text):
   if '://' not in to:assert (R/to.split('#')[0]).exists(),to
 packets={}
 for f in sorted((R/'checks').glob('*-pack.json')):
  k=f.name.split('-')[0];v=read(f)
  receipts=[read(R/'review'/u/'receipt.json') for u in v['seats']]
  assert sum(d['n'] for d in receipts)==v['total']
  packets[k]=dict(votes=v['total'],seats=len(receipts),all_sealed=all(z['complete'] for z in receipts))
 report=dict(study=R.name,route=q['route'],summary=hfile(R/'summary.json'),report=hfile(R/'REPORT.md'),independent=hfile(R/'checks/independent.json'),protocol=hfile(R/'protocol.json'),html=hfile(R/'index.html'),local_html_links=len(tests.links),tabs=len(tests.tabs),details=tests.num_details,rows=tests.rows,offline=True,review=packets,api=0,training=0)
 write(R/'completion.json',report);print(report)
 return report
def seal():
 summary=check()
 assert not (R/'SHA256SUMS').exists()
 now=dict(utc=utc(),stage='COMPLETE',route=summary['route'],api=0,training=0,outcome=hfile(R/'completion.json'),gpu_seconds=read(R/'summary.json')['gpu_seconds'])
 write(R/'progress.json',now,False)
 with (R/'logs/progress.jsonl').open('a') as f:print(json.dumps(now),file=f)
 files=[]
 for p in sorted(R.rglob('*')):
  r=p.relative_to(R)
  if r.parts[0] in ('work','__pycache__') or '__pycache__' in r.parts:continue
  if not p.is_file() or p.suffix in ['.key','.lock','.pyc'] or p.name=='SHA256SUMS':continue
  assert not p.is_symlink() and '\n' not in str(r)
  files.append(f'{hfile(p)}  {r}\n')
 with (R/'SHA256SUMS').open('x') as f:f.writelines(files)
 print(len(files),hfile(R/'SHA256SUMS'))
if __name__=='__main__':{'check':check,'seal':seal}[sys.argv[1]]()

