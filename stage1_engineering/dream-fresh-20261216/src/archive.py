"""Make or check a byte-level inventory after the final report and all reviews."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def finalize():
 protocol()
 res=read(R/'run/results.json');safe=read(R/'checks/returns.json')
 proof=read(R/'checks/independent-all.json')
 assert proof['complete'] and safe['fully_sealed']
 assert proof['hash']==hfile(R/'run/results.json')==read(R/'checks/cells.json')['source']
 assert proof['isolates']==safe['seats'] and sum(safe['counts'].values())==res['review']['ballots']
 assert proof['final_n']==res['n'] and proof['decision']==res['decision']
 assert read(R/'summary.json')['decision']==res['decision']
 assert read(R/'progress.json')['stage']=='COMPLETE'
 for s in ['REPORT.md','METHOD.md','index.html','counts/README.md','counts/paired-cells.csv','logs/replay.log']:
  assert (R/s).is_file() and (R/s).stat().st_size
 files=[]
 # work holds transient, tool-specific files. No data, code, receipts or final logs there.
 for rel in sorted([p.relative_to(R) for p in R.rglob('*')]):
  if rel.parts[0]=='work' or rel.name=='SHA256SUMS' or '__pycache__' in rel.parts:continue
  p=R/rel
  assert not p.is_symlink()
  if p.is_dir():continue
  assert p.is_file() and '\n' not in str(rel) and '\\' not in str(rel)
  files.append(f'{hfile(p)}  {rel}\n')
 lines=''.join(files);listing=R/'SHA256SUMS'
 if listing.exists():
  assert lines==listing.read_text()
 elif sys.argv[1:]==['--write']:
  with listing.open('x') as f:f.write(lines)
 else:raise FileNotFoundError(listing.name)
 print('Manifest OK',len(files),'SHA256SUMS',hfile(listing))
if __name__=='__main__':finalize()
