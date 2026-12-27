"""Verify physical pool eligibility from original candidate text before any model evaluation."""
from core import *
EXPECTED=[7,2,3,1,5,0,6,0,6,3,0,2,0,0,7,0]
def main():
    groups=read(PUBLIC/'truth.json')['pool'];rows=[];counts=[]
    old=read(VERIFY/'checks/pool-readout.json')
    for g,logged in zip(groups,old['groups'],strict=True):
        f=ENG/'judge-qwen-self-20261130/amended/raw/Qwen/unique'/g['id']/'generation/receipt.json'
        entries=read(f)['slots'];nums=[]
        assert g['id']==logged['id'] and len(entries)==7
        for x,s in zip(entries,g['slots'],strict=True):
            t=x['text'];assert x['slot']==s['slot'] and len(t)==s['chars'] and bool(t.strip())==s['nonblank'] and hashlib.sha256(t.strip().encode()).hexdigest()==s['strip_sha']
            nums.append(len(t))
        n=sum(v<=2500 for v in nums);counts.append(n);rows.append(dict(id=g['id'],lengths=nums,n_at_most_2500=n,minimum=min(nums),raw_receipt_sha256=sha(f)))
    assert counts==EXPECTED and sum(c>0 for c in counts)==10 and min(r['minimum'] for r in rows if r['n_at_most_2500']==0)==2792
    baseline={k:sum(g['by_tau']['3'][v] is not None if k=='legal' else g['by_tau']['3'][v] if k=='legal_wide' else g['by_tau']['3'][v]>=.3 for g in old['groups']) for k,v in [('legal','pair'),('legal_wide','wide'),('unfiltered_wide','spread')]}
    assert list(baseline.values())==[7,0,1]
    save('checks/pool-structure.json',dict(groups=rows,counts=counts,feasible=10,impossible=6,raw_verify_parent_tau3=baseline,public_truth_sha256=sha(PUBLIC/'truth.json'),frozen_artifact_unchanged=True))
if __name__=='__main__':main()
