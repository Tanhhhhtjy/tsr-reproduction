from pathlib import Path
import sys,subprocess,time,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
while not ((P/'progress.json').exists() and read(P/'progress.json').get('stage')=='all_raw_sealed'):time.sleep(15)
for name in ('verify','measure','check','report'):
    cmd=[str(PY),'-IB',str(P/'src'/(name+'.py'))];print(utc(),cmd,flush=True);subprocess.run(cmd,check=True)
assert all((P/link).exists() for link in re.findall(r'\]\(([^)]+)\)',(P/'REPORT.md').read_text()))
core=[p for p in P.iterdir() if p.is_file() and p.name!='evidence-index.json']
write(P/'evidence-index.json',{str(f.relative_to(P)):sha(f) for f in sorted(core+list((P/'src').glob('*.py'))+list((P/'provenance').glob('*')))})
