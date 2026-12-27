from pathlib import Path
import json,os,datetime
R=Path(__file__).resolve().parents[1]
os.umask(0o077)
seats=['sun','rain','cloud','mist']
complete=sum(int((R/'review'/s/'receipt.json').is_file()) for s in seats)
n=sum(len(json.loads(f.read_bytes())) for f in (R/'review').glob('*/progress.json'))
stage='IN_REVIEW'
if complete==4:stage='SEALED'
if (R/'checks/independent.json').exists():stage='AUDITED'
if (R/'REPORT.md').exists() and stage=='AUDITED':stage='COMPLETE'
a=dict(time=datetime.datetime.now(datetime.timezone.utc).isoformat(),stage=stage,returned=n,total=200,sealed=complete,training=0,gpu_seconds=0,external_api=0)
(R/'progress.json').write_text(json.dumps(a,indent=1)+'\n')
with (R/'logs/progress.jsonl').open('a') as f:f.write(json.dumps(a)+'\n')
print(a)

