"""Validate the local M1 artifacts against the previously checked B0 fingerprint."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT,load,pin,sha,dump
def main():
    manifest=load(OUT/'inputs/execution.json')
    base=Path(load(OUT/'inputs/config.json')['base'])
    files=manifest['model_fingerprint']
    for name,h in files.items():pin(base/name,h)
    prior=OUT.parent/'preflight'
    for name in ['workspace','objectives','render']:
        old=(prior/'src'/(name+'.py')).read_bytes()
        new=(OUT/'src'/(name+'.py')).read_bytes()
        assert new==old.replace(b'<=4096',b'<=11264')
    dump(OUT/'checks/base-and-path-identity.json',dict(passed=True,base_files=files,base=str(base),
        serialization_and_loss_sources_byte_identical_after_replacing_only_cap=True,script_sha256=sha(Path(__file__))))
if __name__=='__main__':main()
