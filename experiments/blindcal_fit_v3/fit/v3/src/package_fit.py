"""Copy only the read-only evidence package, no single-row text, weights, or raw review data."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
def main():
    clear_devices()
    repo=ROOT/'tsr-reproduction';dest=repo/'experiments/blindcal_fit_v3'
    assert subprocess.check_output(['git','branch','--show-current'],cwd=repo).strip()==b'exp/judge-tjy'
    record='--record'in sys.argv
    files={p.name:p for p in [F.parent/'FIT_REPORT.md',F.parent/'FIT_SUMMARY.json',V3/'FIT_REPLAY.md']}
    for path in list(HERE_F.glob('*.py'))+[V3/name for name in ['cache-protocol.json','cache-freeze.json','checks/guard.json','checks/packed.log','checks/initial.json','checks/amendment.json','checks/gradient.json','checks/scheduler.json','checks/seal.log','run/supply-audit.json','run/independent-near.json','run/segments/01/lease-final.json']]:
        files['fit/v3/'+str(path.relative_to(V3))]=path
    files['README.md']=V3/'FIT_REPLAY.md'
    files['D2_REPORT.md']=V3/'D2_LINK.md'
    for k,p in files.items():
        x=p.read_bytes();assert not p.is_symlink()
        assert p.stat().st_size<250000
        if p.suffix=='.json':
            for z in [b'"candidates": [',b'"question": "',b'"ids": [',b'"output": "',b'"targets": [']:assert z not in x,(p.name,z)
        if record:put(dest/k,x,True)
        assert hashfile(dest/k)==sha(x)
    assert set(files)=={str(t.relative_to(dest)) for t in dest.rglob('*')if t.is_file()}
    print(compact(dict(files=len(files),package=idh({k:hashfile(p)for k,p in files.items()}))))
if __name__=='__main__':main()
