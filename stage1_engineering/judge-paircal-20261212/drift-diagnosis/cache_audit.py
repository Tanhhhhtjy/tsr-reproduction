"""Read-only verification of cached training artifacts, without model initialization."""
from decode import *
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
def main():
    plan_sha=read(S/'eligibility/result.json')['files']
    for name,digest in plan_sha.items():
        assert file(S/'eligibility'/(name+'.json'))==digest
    idxs={k:read(V/(k+'-rows.json')) for k in ('first','rest')}
    for k,v in idxs.items():
        assert read(V/(k+'-audit.json'))['index_sha']==file(V/(k+'-rows.json')) or read(V/(k+'-audit.json'))['index_sha']==file(R/'inputs'/k/'index.json')
    assert set(loc)==set(idxs['first'])|set(idxs['rest']) and len(loc)==11850
    tape=read(S/'eligibility/tapes.json')
    def check(k):
        b=loc[k]['bank'];sid=sha(k.encode())
        meta=loc[k]['ref']; ix=idxs[b][k]; folder=R/'raw'/b/sid
        dep=R/'inputs'/b/meta['data']; orig=folder/'receipt.json'; lg=folder/'logits.safetensors'
        assert file(dep)==meta['sha'] and file(orig)==ix['sha']
        d=read(orig);assert d['logits_sha']==file(lg)
        data=d['packed']['data']; assert data==tape[k]
        assert k==d['key'] and meta['layout']==data['binding']['physical_sha'] and data['binding']['protocol']==pin
        return ('human' if k.split('/')[0].isdigit() else 'program', b, sum(p.stat().st_size for p in (dep,orig,lg)))
    with ThreadPoolExecutor(4) as e: cache=list(e.map(check,sorted(loc)))
    bank=S/'anchors/teacher'; arch=read(bank/'index.json')
    assert len(arch)==168 and file(bank/'index.json')==read(S/'anchors/result.json')['teacher_index']
    rows=Counter();counts=Counter(); nbytes=0
    for k,v in arch.items():
        f=bank/(sha(k.encode())+'.safetensors')
        assert k==v['stream']+'/'+v['key'] and file(f)==v['sha'] and v['kl']==0
        rows[v['stream']]+=v['n'];counts[v['stream']]+=1;nbytes+=f.stat().st_size
    out=dict(pin=pin,files=plan_sha,layout_receipt_and_row_tensors_passed=len(cache),by_kind=Counter(x[0] for x in cache),by_bank=Counter(x[1] for x in cache),
        cache_bytes=sum(x[2] for x in cache),teachers=counts,teacher_rows=rows,teacher_bytes=nbytes,teacher_index=file(bank/'index.json'),
        method='SHA256 of input NPZ, receipt, score tensor for each direction and comparison of tape and binding; all teacher SHA256; no teacher forward. Old lineage preserved.')
    save('cache-audit.json',out);print(out)
if __name__=='__main__': main()
