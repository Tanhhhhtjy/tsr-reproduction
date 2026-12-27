"""Run the unit tests, calibration and separate verifier and index the returned evidence."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]


def main():
    commands=[('test_stage_a.py','logs/tests.log'),('stage_a.py','logs/calibration.log'),('verify.py','logs/verification.log')]
    records=[]
    for script,log in commands:
        start=datetime.now(timezone.utc).isoformat();tic=time.monotonic()
        cmd=[sys.executable,'-I','-B',str(ROOT/'src'/script)]
        with (ROOT/log).open('w') as stream:
            run=subprocess.run(cmd,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
        records.append(dict(argv=cmd,start_utc=start,end_utc=datetime.now(timezone.utc).isoformat(),
                            seconds=time.monotonic()-tic,exit_code=run.returncode,log=log))
        (ROOT/'logs/commands.json').write_text(json.dumps(records,indent=2)+'\n')
        run.check_returncode()
    verified=json.loads((ROOT/'logs/verification.log').read_bytes())
    if verified['passed'] is not True:raise ValueError('independent arithmetic check incomplete')
    (ROOT/'verification.json').write_text(json.dumps(verified,indent=2)+'\n')
    names=['lambda.json','length-summary.json','row-evidence.json','global-intervals.json','input-hashes.json',
        'code-hashes.json','verification.json','logs/commands.json',*(log for _,log in commands)]
    (ROOT/'evidence-index.json').write_text(json.dumps(dict(stage='A',artifacts_sha256={
        name:sha256((ROOT/name).read_bytes()).hexdigest() for name in names}),indent=2)+'\n')


if __name__=='__main__':main()
