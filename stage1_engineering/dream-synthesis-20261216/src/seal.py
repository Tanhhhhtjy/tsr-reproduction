"""Record completion after successful replay, without modifying any prior study."""
import sys
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *
def main():
 replay=R/'logs/replay2.log'
 assert replay.read_text().splitlines()[-1]=='OFFLINE_REPLAY_OK'
 s=read(R/'summary.json');index=read(R/'checks/publication.json');assert index['verified']
 assert sha(R/'index.html')==index['page']and sha(R/'summary.json')==index['summary']
 assert all(sha(P/f)==h for f,h in index['documents'].items())
 checks=read(R/'checks/registry.json');assert s['inputs']==checks['n']==3249
 end=datetime.fromtimestamp(replay.stat().st_mtime,tz=timezone.utc).isoformat()
 emit('progress.json',dict(completed_utc=end,phase='DEVELOPMENT_SYNTHESIS_VERIFIED',report=sha(R/'REPORT.md'),summary=index['summary'],publication=sha(R/'checks/publication.json'),verified_upstream=checks['n'],
    verified_upstream_bytes=checks['raw_bytes'],elapsed_gpu_seconds_for_this_merge=0,spent_in_eight_included_20261216_studies=s['resources'],eta_seconds=0,
    new_answers=0,formal_ranking='NOT_ACCESSED',new_fit=0,prior_scientific_routes_unchanged=True,open_scientific_choice='prospective unselected prompt comparison size and blind reading resources, proposal only',
    technical_recoveries=['zero-probability tie column at k=1 initialized explicitly','map archived Mi to M1 as in original source','map null direct votes to inconclusive prior to arithmetic','HTML table has no row-total field. Verify every visible vote count','validate self-referential publication link after writing receipt','exclude publication receipt from its own output dependency. Reran full CPU suite successfully.'],
    unresolved_technical_errors=0,command='bash src/replay.sh',verified_log=sha(replay),browser_visual_inspection=False))
 files=sorted(p for p in R.rglob('*')if p.is_file()and p!=R/'SHA256SUMS')
 assert all(not p.is_symlink() and (p.resolve().is_relative_to(R)) for p in files)
 serial=''.join(sha(p)+'  '+str(p.relative_to(R))+'\n'for p in files)
 vault=R/'SHA256SUMS'
 if vault.exists():assert vault.read_text()==serial
 else:vault.write_text(serial)
 print('sealed',len(files),sha(vault))
if __name__=='__main__':main()
