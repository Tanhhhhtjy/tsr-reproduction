"""Read-only delivery consistency check, no model initialization."""
from pathlib import Path
import re,hashlib,os,json,sys,math,urllib.parse
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];P=R.parent.parent;A=P/'analysis'/R.name
def load(path):return json.loads((R/path).read_bytes())
def h(path):
 p=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1<<22),b''):p.update(b)
 return p.hexdigest()
def q(p,v):assert p.is_file() and h(p)==v,p
pins={}
def pin(path,v):
 p=Path(path).resolve()
 assert p.is_relative_to(P)
 if p in pins:assert pins[p]==v
 else:q(p,v);pins[p]=v
a=load('protocol.json');assert a['state']=='FROZEN'
pin(R/'protocol.json',load('freeze.json')['sha256'])
for path,digest in a['pins'].items():pin(P/path,digest)
for f,fields in [('binding',['input_sources','archive_hashes','renderer']),('reserve',['pins']),('order',['source']),('bounds',['pins'])]:
 data=load('checks/'+f+'.json')
 for f2 in fields:
  for p,x in data[f2].items():pin(P/p,x)
for name in ['reserve','bounds']:
 z=load('checks/'+name+'.json')
 pin(R/'src'/f'{name}.py',z['source' if name=='reserve' else 'program'])
 pin(R/'checks'/('vote-rows.json' if name=='bounds' else 'reserve-rows.json'),z['rows'])
 v=load('checks/'+name+'-independent.json')
 pin(R/'src'/f'verify_{name}.py',v['code'])
 assert v['verified']
pin(A/'RESERVE.md',load('checks/reserve.json')['sha'])
pin(A/'ORDER.md',load('checks/order.json')['plan'])
pin(A/'DISPUTES.md',load('checks/disputes.json')['plan'])
pin(R/'src/disputes.py',load('checks/disputes.json')['script'])
pin(R/'src/verify_disputes.py',load('checks/disputes-independent.json')['script'])
pin(R/'checks/disputes.json',load('checks/disputes-independent.json')['source'])
pin(R/'checks/dispute-rows.json',load('checks/disputes.json')['rows'])
pin(R/'src/order.py',load('checks/order.json')['program'])
pin(R/'index.html',load('checks/chart.json')['html'])
pin(R/'src/visual.py',load('checks/chart.json')['script'])
pin(R/'src/analyze.py',load('checks/tally-tests.json')['analysis'])
pin(R/'src/test_analysis.py',load('checks/tally-tests.json')['source'])
assert load('checks/chart.json')['rows']==14
assert load('checks/assets.json')['passed'] and load('checks/preflight.json')['passed']
checks=load('checks/independent.json');assert checks['checked']
pin(R/'src/independent.py',checks['script'])
pin(R/'raw/read.json',checks['source'])
pin(R/'checks/stats.json',checks['stats'])
pin(R/'resource-ledger.json',checks['ledger'])
ledger=load('resource-ledger.json')
assert ledger['api']==ledger['training']==0
assert all(v['status'] in ['SEALED','RELEASE_CONFLICT'] for v in ledger['leases'])
for v in ledger['leases']:
 if v['status']=='RELEASE_CONFLICT':assert v['foreign']
 assert v==load('run/'+v['lease']+'-lease.json')
 assert (R/'logs'/(v['lease']+'.log')).exists()
 pin(R/'src/drive.py',v['driver_sha']);pin(R/'src/worker.py',v['worker_sha'])
t=load('raw/read.json')
assert t['n']==(850 if t['control_ok'] else 32) and t['n']==len(t['rows'])
for y in t['rows']:
 pin(P/y['row'],y['sha256']);assert y==load('raw/'+y['id']+'.json')
id0=t['rows'][0]['id']
pin(R/'raw'/(id0+'_repeat.npy'),t['rows'][0]['sha256'])
assert len(list((R/'raw').glob('*.npy')))==t['n']+1
summary=load('summary.json')
assert summary['route']==checks['route']==load('checks/stats.json')['route']
assert summary['runtime']['seconds']==sum(z['seconds'] for z in ledger['leases'])==ledger['seconds']
assert summary['runtime']['rows']==t['n']+1
assert summary['first_pass']==load('checks/reserve.json')['summary']['all']['first']
assert summary['all_full']==load('checks/bounds.json')['counts']['all5']['n']
assert summary['protocol']==checks['protocol'] and not summary['training_or_promotion']
assert load('progress.json')['stage']=='DONE' and load('progress.json')['route']==checks['route']
for rel,hh in summary['evidence'].items():pin(R/rel,hh)
pin(R/'summary.json',load('progress.json')['summary'])
cs=load('checks/stats.json')
for k,v in {'source':'src/analyze.py','rows':'checks/scored-rows.json','votes':'checks/vote-rows.json','raw':'raw/read.json'}.items():pin(R/v,cs['pins'][k])
for tag in ('length','rounding','choice','match'):
 d=load(f'checks/{tag}.json')
 if tag=='length': d=d['pins']
 pin(A/(tag.upper()+'.md'),d['plan'])
 pin(R/'src'/f'{tag}.py',d['program' if tag=='length' else 'script'])
 pin(R/'checks'/f'{tag}-rows.json',d['rows'])
 pin(R/'checks/scored-rows.json',d[{'length':'scored','rounding':'old'}.get(tag,'source')])
 if tag in ('length','rounding'):pin(R/'raw/read.json',d['source' if tag=='length' else 'input'])
 if tag in ('length','match'):pin(R/'checks/bounds-independent.json',d['links' if tag=='length' else 'old'])
u=load('checks/choice-independent.json')
pin(R/'src/verify_choice.py',u['source']);pin(R/'checks/choice.json',u['sha'])
assert u['pass_all'] and u['panels']['all']==138
u=load('checks/length-independent.json');assert u['verified']
pin(R/'src/verify_length.py',u['program'])
for k in ['length','rounding']:pin(R/'checks'/f'{k}.json',u[k])
u=load('checks/match-independent.json');assert u['checked'] and u['rows']==137
pin(R/'src/verify_match.py',u['program']);pin(R/'checks/match.json',u['result'])
u=load('checks/choice-chart.json')
pin(R/'src/choice_view.py',u['source']);pin(R/'choice.html',u['html']);assert u['rows']==21
for k in u['anchors']:assert (R/k).exists()
assert (R/'REPORT.md').is_file() and (A/'OUTCOME.md').is_file()
links=0
for path in [*R.glob('*.md'),*A.glob('*.md')]:
 for v in re.findall(r'\]\(([^)]*)\)',path.read_text()):
  if v.startswith('#'):continue
  x=(path.parent/urllib.parse.unquote(v.split('#')[0])).resolve()
  assert x.is_relative_to(P) and x.exists(),(path,v)
  links+=1
manifest=R/'SHA256SUMS'
if manifest.is_file():
 for row in manifest.read_text().splitlines():
  pin((R/row[66:]).resolve(),row[:64])
 print('release manifest',len(manifest.read_text().splitlines()),h(manifest))
print('verified',len(pins),'distinct content digests,',links,'local links,',checks['route'],'and',t['n']+1,'full-vocabulary rows')

