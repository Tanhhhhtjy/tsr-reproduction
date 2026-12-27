"""Byte check of the archived base and all reusable B0 evaluation receipts."""
import sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *
def main():
    start=time.time()
    assets=load(PARENT/'preflight/assets.json');baseline=load(PARENT/'preflight/B0.json')
    assert (sha(PARENT/'preflight/B0.json')==load(PARENT/'preflight/independent-verification.json')['input_sha256']['preflight/B0.json'])
    base={}
    for name,h in assets['base_file_sha256'].items():
        base[name]=sha(MODEL/name);assert base[name]==h
    raw_count=0
    for r in baseline['rows']:
        d=PARENT/'raw/B0'/(r['split']+'-'+str(r['row']))
        assert sha(d/'receipt.json')==r['receipt_sha256']
        assert sha(d/'last.safetensors')==load(d/'receipt.json')['logits_sha256'];raw_count+=2
    assert raw_count==588
    put('preflight/B0-reuse.json',dict(verified=True,base_file_sha256=base,raw_vectors=raw_count,B0_receipt_sha256=sha(PARENT/'preflight/B0.json'),
        original_independent_verification_sha256=sha(PARENT/'preflight/independent-verification.json'),gpu_hours=0,wall_seconds=time.time()-start))
if __name__=='__main__':main()

