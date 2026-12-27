"""Inventory immutable group commits. Works before resume and checks the same files afterward."""
import hashlib, json, struct, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
here=Path(__file__).resolve().parent
run=here.parents[1]
sys.path.insert(0,str(run/'src'))
from paths import filehash, objhash, read, save, PIN, utc
def verify(job):
    stage, cfg, g, index, seal=job
    folder=run/'raw'/stage/g['id']
    done=read(folder/'done.json')
    assert done['keys']==g['keys'] and done['b']==g['b'] and done['seal']==cfg['seal'] and done['protocol']==PIN
    assert done['lease'] in leases
    hashes={'done.json':filehash(folder/'done.json')}
    for k in g['keys']:
        f=folder/k
        r=read(f/'receipt.json');v=r['record'];on=read(f/'online.json')
        assert objhash(v)==r['sha256']==on['sha256']
        assert v['binding']==dict(batch=g['b'],context=cfg['context'],instruction=seal['instruction'],key=k,layout=index[k]['layout'],model=cfg['model'],runtime=cfg['runtime'],tokenizer=seal['tokenizer'])
        assert on['token_sha']==objhash(v['ids']) and on['coords']==v['coords'] and on['row']==v['score_row'] and on['stop']==v['stop']
        assert on['layout']==index[k]['layout'] and on['runtime']==cfg['runtime']
        native=f/'score.safetensors'
        assert (v['coords']['mark'] is not None)==native.exists()==(v['score_row'] is not None)
        if native.exists():
            raw=native.read_bytes();p=8+struct.unpack('<Q',raw[:8])[0];row=json.loads(raw[8:p])['row'];assert row['shape']==[152064]
            kind={'BF16':'torch.bfloat16','F32':'torch.float32','F16':'torch.float16'}[row['dtype']];i,j=row['data_offsets']
            assert hashlib.sha256((kind+'/(152064,)/').encode()+raw[p+i:p+j]).hexdigest()==v['score_row']
            hashes[k+'/score.safetensors']=hashlib.sha256(raw).hexdigest()
        for name in ('receipt.json','online.json'):hashes[k+'/'+name]=filehash(f/name)
    return stage+'/'+g['id'],hashes
leases={x['lease'] for x in read(here/'before/resource-ledger.json')['leases']}
jobs=[];counts={};initial=(here/'sealed-files.json').exists()
old=read(here/'sealed-files.json') if initial else {}
for st in ('witness','cache'):
    cfg=read(run/'checks'/f'{st}-tasks.json');packed=run/'inputs'/cfg['package']
    assert filehash(packed/'seal.json')==cfg['seal']
    seal=read(packed/'seal.json');idx=read(packed/'index.json')
    for n,h in seal['hashes'].items():assert filehash(packed/n)==h
    for g in cfg['groups']:
        if initial and st+'/'+g['id'] not in old:continue
        if not (run/'raw'/st/g['id']/'done.json').exists():continue
        jobs.append((st,cfg,g,idx,seal))
        d=counts.setdefault(st,{});d[str(g['b'])]=d.get(str(g['b']),0)+len(g['keys'])
with ThreadPoolExecutor(8) as workers:rows=dict(workers.map(verify,jobs))
if initial:assert rows==old
else:save(here/'sealed-files.json',rows)
assert counts['cache']=={'1':3220} and counts['witness']['1']==256 and sum(counts['witness'].values())==1016
save(here/('verified-after-resume.json' if initial else 'verified-before-resume.json'),dict(at=utc(),protocol=PIN,counts=counts,committed_groups=len(rows),committed_directions=sum(sum(t.values()) for t in counts.values()),unique_training=3476,remaining=8374,manifest_sha256=filehash(here/'sealed-files.json'),identical_before_after=initial))
print(counts)
