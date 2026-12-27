"""Post-read exclusion audit for the already selected B pairs. Never relabel, substitute, or refit."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from validate import *
def main():
    base=read(W/'results.json');selected=read(W/'pairs.json')['selected'];plans={r['id']:r for r in read(W/'plan.json')['rows']}
    rejected={'B-207':('same substantive point present in negative',["the channel width reduces","width of the depletion region"]),
              'B-411':('same substantive point present in negative',["frequently called can be optimized for speed","code sections that are executed often"]),
              'B-1329':('original three-service comparison incomplete: OneDrive listed under common storage, but individualized comparison covers only Dropbox and Google Drive',["2. File Hosting:","3. Google Drive:"])}
    findings={};keep=[]
    for p in selected['B']:
        rid=p['id'];ref=plans[rid];a,b=[read(W/f"generations/{rid}-{p[k]}.json") for k in ('pos','neg')]
        assert assess(ref,a)[0]=='+' and assess(ref,b)[0]=='-'
        if rid in rejected:
            why,spans=rejected[rid];assert all(s.casefold() in b['text'].casefold() for s in spans)
        else:
            why='no substantive-equivalence or incomplete-task veto on review';spans=[];keep.append(p)
        findings[rid]=dict(keep_before_rebalance=rid not in rejected,reason=why,negative_evidence=spans,positive_file=f"{rid}-{p['pos']}.json",negative_file=f"{rid}-{p['neg']}.json",positive_sha=sha(a['text']),negative_sha=sha(b['text']))
    retained=balanced([[p] for p in keep]);st=base['families']['B']
    n=len(retained);needed=math.ceil(100*st['sampled']/n) if n else None
    assert n==min(len(keep),sum(x['nonshort'] for x in keep)*100//55)
    assert len(findings)==st['retained'] and len(rejected)==3
    save('content-review.json',dict(raw_metrics_sha256=filehash(W/'results.json'),scope='Non-promotional manual exclusion audit on already selected B pairs; original machine pairings and strict rules preserved. No substitute candidate or 4o. Not an independent ground-truth annotation.',findings=findings,raw_balanced_pairs=st['retained'],surviving_content_review_before_rebalance=len(keep),nonshort_before_rebalance=sum(x['nonshort'] for x in keep),conservative_delivery=retained,
          conservative_B_rate=n/st['sampled'],B_target100_prompts_conditional=needed,B_target100_one_GPU_generation_seconds_if_representative=needed*st['seconds']/st['sampled'] if needed else None,code=filehash(Path(__file__))))
    save('stage0-decision.json',dict(decision='NO_GO_FULL',basis='MATH 0/8 with 45 verifier-recognized public train prompts, 30 needed out of the remaining 37. No finite empirical ETA for the joint target. B detector also accepts substantive paraphrases in original prose as missing and incomplete comparisons.',machine_balanced={f:len(l) for f,l in selected.items()},conservative_delivery={f:len(l) if f!='B' else n for f,l in selected.items()},alloc_GPUs_next=0,stage0_gpu='1 x A800-40GB',stage0_cost_USD=0,real_4o_labels_read=False,fit=False,R1=None,R2=None,files={f:filehash(W/f) for f in ['content-review.json','results.json','eta.json','verification.json','diagnostics.json','witness.json','execution-lock.json','public-inputs.json']}))
    print('NO_GO_FULL; machine B',len(findings),'content kept',len(keep),'and length balanced',n)
if __name__=='__main__':main()
