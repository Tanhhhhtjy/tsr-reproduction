"""Compare the local, text-only branch package with the private evidence. No fetch or push."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
def targets():
    out={}
    for ext in ('REPORT.md','REPLAY.md','SUMMARY.json'):
        k='D2_'+ext;out[k]=D.parent/k
    out['README.md']=D.parent/'D2_README.md'
    for k in ['protocol.json','freeze.json','evidence-index.json','lease-final.json','checks/cpu.json','checks/cpu-objective.json','checks/chain.json','checks/first.json','checks/people.json']:
        out['d2/'+k]=D/k
    for k in ['hardware_detail','independent-raw','verification','health','gradients','mechanism','metrics','tape-audit','trace-audit']:
        out['d2/tables/'+k+'.json']=D/'tables'/(k+'.json')
    for d in ['src','analysis']:
        for z in sorted((D/d).iterdir()):
            if z.name in ('prompts.json','fixture-check.json','split-check.json')or z.suffix in ('.py','.sh'):
                out['d2/'+d+'/'+z.name]=z
    return out
def main():
    clear_devices();verify_pin()
    repo=ROOT/'tsr-reproduction';top=repo/'experiments/blindcal_d2'
    assert subprocess.check_output(['git','branch','--show-current'],cwd=repo).strip()==b'exp/judge-tjy'
    files=targets();writing='--record'in sys.argv
    if writing:assert not top.exists()
    hashes={}
    for rel,p in files.items():
        assert p.is_file()and not p.is_symlink()
        masked=p.read_bytes()
        assert b'BEGIN '+b'PRIVATE KEY' not in masked
        for fragment in ([] if p.suffix!='.json' else [b'"target_hashes": [',b'"candidates": [',b'"question": "',b'"target": [',b'"generated_ids":',b'"output": "']):
            assert fragment not in masked,(rel,fragment)
        q=top/rel
        if writing:
            put(q,masked,True)
            if p.suffix=='.sh':q.chmod(0o700)
        assert hashfile(q)==hashfile(p)
        hashes[rel]=hashfile(q)
    assert set(hashes)=={str(q.relative_to(top))for q in top.rglob('*')if q.is_file()}
    print(compact(dict(files=len(hashes),sha=idh(hashes),bytes=sum(t.stat().st_size for t in files.values()),protocol=pin())))
if __name__=='__main__':main()
