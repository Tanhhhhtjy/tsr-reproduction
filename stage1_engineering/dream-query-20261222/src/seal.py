"""Lightweight read-only package verification; CPU and no model access."""
import sys,os,re,hashlib,datetime
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
seen={}
def check(p,s):
 p=p.resolve();assert p.is_relative_to(P) and p.is_file()
 if p not in seen:seen[p]=hfile(p)
 assert seen[p]==s,p
def get(k):return local('checks/'+k+'.json')
f=local('freeze.json');check(R/'protocol.json',f['sha256'])
assert f['sha256']=='d1f61d46fb7a99a65d454b13e74569898d12b816a023bf7a7ae75fe4ee5d8a44'
for tbl in (local('protocol.json')['pins'],get('binding')['sources'],get('anchor')['sources'],get('remainder')['pins']):
 for k,v in tbl.items():check(P/k,v)
s=local('summary.json');v=get('audit-stats');g=local('progress.json')
assert s['status']==v['decision']==g['stage']=='NO_SUPPORTED_SELECTION' and v['verified'] and g['complete']
check(R/'summary.json',v['result_hash'])
assert len(v['bootstrap'])==11 and all(k['agreed']for k in v['bootstrap'].values())
assert len(local('private/rows.json'))==len(set(q['q'] for q in local('private/rows.json')))==597
assert get('tests')['status']=='PASS' and get('preflight')['passed']and get('layout-audit')['layouts']==1076
assert get('audit-read')['alternate_normalization']=={'unchanged':194}
assert get('audit-read')['sign_diff_count_raw_vs_logp']==0
assert get('audit-read')['control_passed']and get('audit-read')['repeat'] and get('bridge')['within_screen']
assert get('ledger')['verified'] and s['resource_seconds']==get('ledger')['gpu_seconds']==g['gpu_seconds']
assert get('ledger')['api']==get('ledger')['generated']==get('ledger')['train']==0
check(R/'resource-ledger.json',get('ledger')['ledger_sha256'])
for arm in get('ledger')['uses']:
 lease=local('run/'+arm['lease']+'-lease.json')
 assert lease['rc']==(0 if arm['status']=='SEALED'else -15)
 if arm['status']=='SEALED':check(R/'raw/read.json',lease['sha256'])
z=local('raw/read.json');assert z['n']==1076 and len(z['rows'])==z['n']
assert Counter(q['lease']for q in z['rows']+[z['repeat']])=={l['lease']:l['claimed'] for l in get('ledger')['uses']}
for q in z['rows']+[z['repeat']]:
 stem=q['uid']+('.repeat' if q['repeat'] else '')
 check(R/'raw'/(stem+'.npz'),q['sha256'])
 assert local('raw/'+stem+'.json')==q
assert len(list((R/'raw').glob('*.npz')))==1077
assert [s[k]['overall']['net']for k in ('cross','same')]==[193,45]
assert [(s[k]['relative']['base']['gained'],s[k]['relative']['base']['lost'])for k in ('cross','same')]==[(25,26),(12,11)]
assert all(get(n)['verified']for n in ['anchor-check','anchor-audit','length-audit','remainder-audit'])
assert get('anchor-audit')['ballots']==836
assert get('length-audit')['n']==123 and get('length')['clear']['to_short']==16
assert get('remainder-audit')['top_5']==[93,96]
o=get('remainder')['total']['at_most']
assert o==[237,282,305,320,323,328,334] and o[0]==get('opportunity')['cross']['counts']['any_Y']
assert o[-1]-o[0]==97 and o[-1]-s['cross']['overall']['base']==140
assert get('flip-insight')['groups']['all']['incr']=={'right':7,'wrong':1,'fixed':56}
class HTML(HTMLParser):
 def __init__(self):
  super().__init__();self.ids=set();self.labels=set();self.links=[];self.n=0;self.cells=[];self.in_td=False
 def handle_starttag(self,t,attrs):
  x=dict(attrs);assert t not in ('script','iframe')and 'src'not in x
  if 'id'in x:assert x['id']not in self.ids;self.ids.add(x['id'])
  if t=='label':self.labels.add(x['for'])
  if t=='a':self.links.append(x['href'])
  if t=='input':assert x['name']=='v' and x['type']=='radio';self.n+=int('checked'in x)
  if t=='td':self.in_td=True
 def handle_endtag(self,t):
  if t=='td':self.in_td=False
 def handle_data(self,x):
  if self.in_td:self.cells.append(x.strip())
vis=HTML();txt=(R/'index.html').read_text();vis.feed(txt)
assert vis.n==1 and vis.labels=={'c','s'}and vis.ids=={'c','s','cross','same'}
assert '#c:checked~#same' in txt and '#s:checked~#cross'in txt
expected=[]
for panel in ['cross','same']:
 for k in ('base','current','short','raw'):
  if k not in s[panel]['relative']:continue
  d=s[panel]['relative'][k]
  expected += [str(d['baseline']),str(d['ours']),format(d['net'],'+d'),format(d['CI'][0],'+d')+' 到 '+format(d['CI'][1],'+d')]
assert expected==vis.cells
links=0
for p in [*R.glob('*.md'),*A.glob('*.md'),R/'index.html']:
 for x in (vis.links if p.suffix=='.html' else re.findall(r'\]\(([^)]*)\)',p.read_text())):
  v=(p.parent/x.split('#')[0]).resolve()
  if v==R/'SHA256SUMS' and not v.exists():continue
  assert v.is_relative_to(P) and v.is_file(),(p.name,x)
  links+=1
manifest=R/'SHA256SUMS'
if manifest.exists():
 files=set()
 for line in manifest.read_text().splitlines():
  p=(R/line[66:]).resolve()
  assert (p.is_relative_to(R) or p.is_relative_to(A))and p not in files
  files.add(p);check(p,line[:64])
 all_files=set()
 for home in [R,A]:
  for root,dirs,names in os.walk(home):
   dirs[:]=[d for d in dirs if d not in ('tmp','work')]
   for f in names:
    if f not in ('SHA256SUMS','controller.lock'):all_files.add((Path(root)/f).resolve())
 assert files==all_files
 print('manifest',len(files),hfile(manifest))
print('PASS',len(seen),'SHA-256 records,',links,'links, both views, 1077 stored inputs including repeat, 597 questions, 836 archived votes. No new model calls.')
