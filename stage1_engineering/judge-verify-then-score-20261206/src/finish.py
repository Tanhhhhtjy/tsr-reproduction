from pathlib import Path
import sys,subprocess,os,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def main():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    while True:
        if (P/'progress.json').exists() and read(P/'progress.json').get('stage')=='all_raw_sealed':break
        time.sleep(15)
    for script in ('verify','format_forensics','summarize','check_statistics','report'):
        cmd=[str(PY),'-IB',str(P/'src'/(script+'.py'))]
        print(utc(),cmd,flush=True)
        subprocess.run(cmd,check=True)
    core=['REPORT.md','summary.json','readouts.json','per-view.json','receipt-hashes.json','resource-ledger.json','verification.json','statistics-verification.json','freeze.json','protocol-draft.json','plan.md','layout-bindings.json']
    import re
    assert all((P/t).exists() for t in re.findall(r'\]\(([^)]+)\)',(P/'REPORT.md').read_text()))
    write(P/'evidence-index.json',{str(f.relative_to(P)):sha(f) for f in ([P/t for t in core]+sorted((P/'src').glob('*.py')))})
    for script in ('supplement','append_supplement'):
        subprocess.run([str(PY),'-IB',str(P/'src'/(script+'.py'))],check=True)
if __name__=='__main__':main()
