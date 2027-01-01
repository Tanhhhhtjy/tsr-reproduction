"""Hash all auditable artifacts and check the entire dependency chain. No hidden test or label dump."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
def index():
 guard(True);protocol()
 report=read(V/'report.json')
 assert report['all_pass'] and file(D/'SUMMARY.json')==report['summary'] and file(D/'REPORT.md')==report['report']
 assert read(R/'inference-seal.json')['ledger']==file(D/'resource-ledger.json')
 assert (R/'driver.exit').read_text().strip()=='0'
 files=set()
 for folder in ['src','post','run_src','inputs','reference','results','verification','runtime','checks','logs']:
  for p in (D/folder).rglob('*'):
   if not p.is_file()or p.is_symlink() or any(q in p.parts for q in ('__pycache__','work','adapter-witness')):continue
   if p.name in ('driver.lock','driver.pid') or p.name.startswith('.')or (p.parent==D/'logs' and p.name.startswith(('post-','completed'))):continue
   files.add(p)
 for n in ['protocol.json','freeze.json','STAGE0.md','REPORT.md','REPLAY.md','SUMMARY.json','TABLES.md','resource-ledger.json']:
  files.add(D/n)
 digest=hashes(files)
 for section in [read(D/'freeze.json')['files'],read(R/'binding.json')['files'],read(D/'SUMMARY.json')['verified']]:
  for key,value in section.items():assert digest[key]==value,key
 for stage in STAGES:
  for key,value in eligible(stage).get('parts',{}).items():assert digest[key]==value
 obj=dict(protocol=PROT,freeze=LOCK,count=len(files),bytes=sum(p.stat().st_size for p in files),files=digest,
    excluded='mutable top-level progress, execution PID/lock, scratch and temporary test weights, post-run console logs, final receipt to project')
 dump(D/'evidence-index.json',obj)
 print('recorded hashes',len(files),file(D/'evidence-index.json'))
def verify():
 guard(True);protocol()
 data=read(D/'evidence-index.json')
 assert data['count']==len(data['files']) and data['protocol']==PROT and data['freeze']==LOCK
 for k,h in data['files'].items():
  v=D/k;assert v.resolve().is_relative_to(D) and not v.is_symlink() and file(v)==h,k
 assert sum((D/k).stat().st_size for k in data['files'])==data['bytes']
 print('verified',data['count'],data['bytes'],file(D/'evidence-index.json'))
if __name__=='__main__':
 if sys.argv[1:]==['--verify']:verify()
 else:assert not sys.argv[1:];index()
