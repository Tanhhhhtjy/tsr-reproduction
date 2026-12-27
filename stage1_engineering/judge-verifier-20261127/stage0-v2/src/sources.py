from workspace import *
def main():
    t=time.time()
    previous=load(ENG/'judge-hs3-20261126/preflight/checks/source-integrity.json')
    for path,h in previous['used'].items():pin(path,h)
    model=load(B/'model-integrity.json')
    for fname,h in model['verified'].items():pin(Path(model['path'])/fname,h)
    original=OUT.parent/'stage0';p=load(original/'checks/protection-sources.json')
    pin(original/'withheld/protected.jsonl.gz',p['protected_sha256'])
    for path,h in p['added_sources'].items():pin(path,h)
    for x in p['original_sources']:pin(x['file'],x['sha256'])
    cv=load(OLD/'cache-verification.json');rp=load(ENG/'judge-hs3-20261126/preflight/inputs/replay.json')
    for i,h in enumerate(cv['receipt_sha256_by_position']):pin(OLD/'replay'/f'{i:04}.json',h)
    assert [x['position'] for x in rp['natural']]==cv['natural_positions_in_order']
    for x in rp['natural']:
        pos=x['position'];assert x['receipt_sha256']==cv['receipt_sha256_by_position'][pos]
        receipt=load(OLD/'replay'/f'{pos:04}.json')
        assert receipt['status']=='natural_stop' and len(receipt['answer_ids'])==x['answer_tokens'] and receipt['answer_ids'][-1]==128001
    nat=cv['natural_positions_in_order']
    base_positions=load(ENG/'judge-srkl-20261126/preflight/inputs/replay.json')['block_positions'];assert base_positions==nat+nat[:86]
    blocks=[base_positions[i%1277] for i in range(1500)];assert blocks==rp['block_positions'][:1500]
    dump(OUT/'inputs/replay.json',dict(natural=rp['natural'],block_positions=blocks,excluded=rp['excluded']))
    dump(OUT/'checks/source-integrity.json',dict(verified=True,model=model,protected=p,replay_cache=sha(OLD/'cache-verification.json'),
        schedule_blocks=len(blocks),unique_natural=len(nat),originals=previous['used'],protocol=sha(DEC),runtime_s=time.time()-t))
if __name__=='__main__':main()
