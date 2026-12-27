"""Check the complete package without evaluating or scoring any new model output."""
import sys,os,json,hashlib,re,math,subprocess
from pathlib import Path
from html.parser import HTMLParser
from fractions import Fraction
D=Path(__file__).resolve().parents[1];P=D.parents[1]
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
h=lambda x:hashlib.sha256(x).hexdigest()
digest=lambda f:h(f.read_bytes())
load=lambda filename:json.loads((D/filename).read_bytes())
def fixed(filename,info):
 f=D/filename
 if f.exists():assert load(filename)==info
 else:f.write_text(json.dumps(info,ensure_ascii=False,sort_keys=True,indent=1)+'\n')
report=(D/'REPORT.md').read_text()
urls=0;links={}
for where in [D,P/'analysis'/D.name]:
 for f in where.glob('*.md'):
  for item in re.findall(r'\]\(([^)]+)\)',f.read_text()):
   full=(where/item.split('#')[0]).resolve()
   assert full.is_file() and full.is_relative_to(P) and full.stat().st_size>0
   links[str(full.relative_to(P))]=digest(full);urls+=1
class Audit(HTMLParser):
 def __init__(self):
  super().__init__();self.ids=set();self.nav=[];self.els=[];self.urls=0
 def handle_starttag(self,t,a):
  p=dict(a);assert 'src'not in p and 'action'not in p and 'srcset'not in p
  if t not in ('br','meta','hr','img','input'):self.els.append(t)
  if 'id'in p:
   assert p['id']not in self.ids;self.ids.add(p['id'])
  if 'href'in p:
   assert p['href'].startswith('#')
   self.nav.append(p['href'][1:])
 def handle_endtag(self,t):assert self.els.pop()==t
p=Audit();p.feed((D/'index.html').read_text());p.close()
assert not p.els and set(p.nav)<=p.ids and len(p.nav)==5
d=load('summary.json');paths=d['files']
assert len(d['sources'])==12 and len(paths)==24
for file,key in paths.items():
 src=D.parent/file
 assert digest(src)==key
for file,key in d['sources'].items():assert digest(D.parent/('dream-'+file)/'SHA256SUMS')==key
m=load('checks/menu.json')
run=lambda flag: subprocess.check_output([sys.executable,'-IB',str(D/'src/menu.py'),flag])
assert json.loads(run('--self-test'))==m
assert h(run('--menu'))==m['menu_sha']and m['verified']and m['ids']==546
proof=load('checks/requirements.json')['scenarios'];assert sum(b['states']for b in proof.values())==11760
assert [round(float(Fraction(sum(math.comb(n+11,j)for j in range(n+1)),2**(11+n))),5)for n in (3,4)]==[.02869,.05923]
u=d['results'];extra=u['shortlist']['body'];y=extra['grid'][2]
assert u['public']['drop']==[125,97,43,194]and y[0]==270 and y[1]==19 and y[3:5]==[6,13]and extra['choice']==[45,15,6,54]
assert u['paired']['training']==[34,32,28,119]
assert u['requirements'][-1]==[6,3,5]and u['control']['passing']==[]
assert all(f'{x:.2f}' in report for x in (y[2],-y[5],y[6]))
budget=load('resource-ledger.json')
assert round(budget['wall_sum_seconds'])==3*3600+52*60+42
assert budget['training']==budget['gpu']==budget['external']==0
assert abs(sum(w['elapsed_s']for w in budget['jobs'].values())-budget['wall_sum_seconds'])<.0001
ui=json.loads((D/'logs/ui.05').read_text().splitlines()[-1])
assert ui['states']==22464 and ui['ok']and not ui['browser']
x=dict(ok=True,links=links,n_links=urls,html=dict(hash=digest(D/'index.html'),ids=len(p.ids),local_sections=len(p.nav),states=ui['states'],native_browser=False),source_files=len(paths),source_manifests=len(d['sources']),sha=digest(D/'summary.json'),menu_sha=m['menu_sha'],menu_negative_cases=m['bad_inputs'],access='offline')
fixed('checks/verified.json',x)
fixed('progress.json',dict(status='DEVELOPMENT_REVIEW_COMPLETE',model_jobs_finished=5,running_jobs=0,decision='NO_METHOD_ADVANCE',further_evidence='PAIR_UNRESOLVED',action='keep historical decision and full legal pools; no training or additional ballots',ledger=digest(D/'resource-ledger.json'),summary=x['sha'],verified=digest(D/'checks/verified.json')))
print(json.dumps(dict(status='PASS',links=urls,n_files=len(paths),ids=len(p.ids),menu=m['n'],sha=x['sha'],ui=ui['states'])))
