"""Re-run the original independent decontamination/grade audit with its only output redirected."""
import sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import ENG, OUT, B, OLD, load, dump, pin, sha
def main():
    start=time.time()
    d=OUT.parent/'d0'
    original=ENG/'judge-srkl-20261126/preflight'
    hist=load(original/'inputs/sources.json')['pins']
    used=[B/'model-integrity.json',B/'formal/cache-verification.json',B/'config.json',B/'src/common.py',B/'formal/src/runtime.py',ENG/'judge-stage1-20261119/rebuild/env-spec.json',ENG/'judge-stage1-20261119/rebuild/environment-receipt.json']
    for p in used:pin(p,hist[str(p)])
    model=load(B/'model-integrity.json')
    for rel,digest in model['verified'].items():pin(Path(model['path'])/rel,digest)
    registry=load(d/'metadata/reference-registry.json')
    for ref in registry['sources']:pin(ref['file'],ref['sha256'])
    sys.path.insert(0,str(d/'src'))
    import verify as previous
    def capture(target,obj):
        assert target=='metadata/independent-readback.json'
        archived=load(d/target)
        assert obj==dict(archived,summary_sha256=sha(d/'summary.json'))
        dump(OUT/'checks/d0-source-readback.json',obj)
    previous.save=capture
    previous.run()
    replay=load(original/'inputs/replay.json')
    cache=load(OLD/'cache-verification.json')
    assert cache['passed'] and replay['block_positions']==cache['natural_positions_in_order']+cache['natural_positions_in_order'][:86]
    for i,expected in enumerate(cache['receipt_sha256_by_position']):pin(OLD/'replay'/f'{i:04}.json',expected)
    for r in replay['natural']:
        receipt=load(OLD/'replay'/f"{r['position']:04}.json")
        assert receipt['status']=='natural_stop' and receipt['answer_ids'][-1]==128001 and len(receipt['answer_ids'])==r['answer_tokens']
        assert r['receipt_sha256']==cache['receipt_sha256_by_position'][r['position']]
    dump(OUT/'checks/source-integrity.json',dict(verified=True,model=model,public_reference_files_verified=len(registry['sources']),replay_source_sha256=sha(original/'inputs/replay.json'),
       verified_replay_receipts=len(cache['receipt_sha256_by_position']),cache_counts=cache['counts'],protected_registry_sha256=sha(d/'metadata/reference-registry.json'),
       D0_independent_readback=sha(OUT/'checks/d0-source-readback.json'),used={str(p):sha(p) for p in used},wall_s=time.time()-start))
if __name__=='__main__':main()
