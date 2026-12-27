"""CPU-only accounting of the 48-prompt probe. No formal fitting entry point."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
from validate import choices,balanced,best_key
from math import ceil,sqrt

def ci(n,k):
    z=1.96;p=k/n;d=1+z*z/n
    c=(p+z*z/(2*n))/d;w=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0,c-w),min(1,c+w)]
def main():
    p=read(W/'plan.json');lock=read(W/'execution-lock.json')
    assert filehash(W/'plan.json')==lock['plan'] and filehash(PR)==p['protocol']
    for n,h in lock['sources'].items():assert filehash(W/'src'/n)==h,n
    assert read(W/'generation-complete.json')['n']==384 and read(W/'witness.json')['passed']
    rows=p['rows'];records={};sha_blobs={};dp={};eligible={};obs={}
    for row in rows:
        rr=[]
        for k in range(8):
            path=W/f"generations/{row['id']}-{k}.json";r=read(path)
            assert r['id']==row['id'] and r['k']==k and r['n_tokens']==len(r['token_ids'])
            assert r['prompt_sha256']==sha(r['prompt']) and r['lock']==filehash(W/'execution-lock.json')
            assert r['seed']==int(sha('20261122:'+row['id']+':'+str(k))[:8],16)%2147483647
            rr.append(r);sha_blobs[path.name]=filehash(path)
        records[row['id']]=rr
    # Holdout-2 has priority, followed by Stage-1, validation generations, then training.
    bank=Near()
    for source,rs in [('H2',read(H2)['rows']),('S1',read(H)['rows'])]:
        for row in rs:
            for c in row['candidates']:
                bank.put(f"{source}:{row['row']}:{c['id']}",c['text'])
    skip={};prot={}
    for fam in ('V','MATH','B','A'):
        new=[];prior={}
        for row in sorted((r for r in rows if r['family']==fam),key=lambda r:r['id']):
            rid=row['id'];out=records[rid]
            for r in out:
                if not r['text'].strip():continue
                hit=bank.hit(r['text'])
                prior_same=rid.startswith('V-') and hit and hit.startswith('S1:'+rid[2:]+':')
                if hit and not prior_same:skip[rid,r['k']]=hit
                key=norm(r['text'])
                if key in prior and prior[key]!=rid:skip[rid,r['k']]=prior[key]
                prior[key]=rid;new.append((f"{rid}/{r['k']}",r['text']))
        for key,txt in new:bank.put(key,txt)
    for row in rows:
        rid=row['id'];ass,pairs=choices(row,records[rid]);obs[rid]=ass
        for e in ass:
            if (rid,e['k']) in skip:e['duplicate_protected']=skip[rid,e['k']]
        eligible[rid]=[x for x in pairs if (rid,x['pos']) not in skip and (rid,x['neg']) not in skip]
    stats={};etas={};totals=[];fit=False
    for fam,goal in [('A',100),('B',100),('MATH',30),('V',30)]:
        ids=[r['id'] for r in rows if r['family']==fam];groups=[eligible[i] for i in ids];n=len(ids)
        selected=balanced(groups);dp[fam]=selected
        labels=[a for rid in ids for a in obs[rid]]
        tt=[read(t) for t in sorted((W/'logs').glob('timing-'+fam+'-*.json'))]
        assert sum(t['trajectories'] for t in tt)==8*n
        sec=sum(t['wall_seconds'] for t in tt);tokens=sum(t['output_tokens'] for t in tt)
        feasible=[opts for opts in groups if opts];k=len(selected);nl=sum(p['nonshort'] for p in selected)
        Lmax=sum(any(p['nonshort'] for p in opts) for opts in feasible);Lmin=sum(all(p['nonshort'] for p in opts) for opts in feasible)
        stats[fam]=dict(sampled=n,raw_generations=len(labels),positive=sum(a['label']=='+' for a in labels),negative=sum(a['label']=='-' for a in labels),unusable=sum(a['label']=='unknown' for a in labels),reason_histogram=dict(Counter(a['reason'] for a in labels)),finish_histogram=dict(Counter(a['finish'] for a in labels)),generation_engine_failures=0,protected_duplicate_outputs=sum('duplicate_protected' in a for a in labels),dual_verified_prompts=len(feasible),num_with_a_close_pair=sum(any(p['close'] for p in opts) for opts in feasible),distinct_feasible_pairs=sum(map(len,feasible)),nonshort_minmax_if_all_retained=[Lmin,Lmax],retained=k,retained_within_20pct=sum(s['close'] for s in selected),nonshort=nl,nonshort_fraction=nl/k if k else None,coverage=k/n,output_tokens=tokens,output_tokens_per_second=tokens/sec,seconds=sec,peak_device_GiB=max(t['peak_device_bytes'] for t in tt)/2**30)
        fr=p['frames'][fam];frame=fr.get('after_dedup',fr.get('independent'));need=ceil(goal*n/k) if k else None
        rates=ci(n,k)
        etas[fam]=dict(target=goal,independent_frame=frame,authored=fr.get('authored_cards'),observed_retained_rate=k/n,projected_prompts_including_probe=need,trajectories=8*need if need else None,approx_one_GPU_wall_seconds=need*sec/n if need else None,rate_range_rough_wilson=rates,
            seconds_per_prompt=sec/n,coverage_within_frame_at_point_rate=(need<=frame) if need else None,comment='Plug-in estimate conditional on similar task distribution, decoding and deterministic length balancing. Wilson diagnostic ignores coupling induced by cohort balancing; not a formal interval for full-run time.')
        if need:totals.append(need*sec/n)
    save('labels.json',obs);save('pairs.json',dict(all_eligible=eligible,selected=dp))
    requested_baseline={'A':100,'B':100,'MATH':30,'V':30}
    save('results.json',dict(status='STAGE0_COMPLETE',families=stats,trained=False,R1=None,R2=None,API_calls=0,USD=0,external_labels_opened=False,plan_sha=filehash(W/'plan.json'),lock_sha=filehash(W/'execution-lock.json'),outputs=filehash(W/'pairs.json'),judged_prompt='augmented for B/V; original public math task for A/MATH',sample_source='prompt-only authored B/V cards; not a random sample of the whole 574/300',balanced_rule='maximum distinct retained prompts satisfying >=55% per family; then close matches, total masked-body similarity, hash ties',length_pref='5*abs(delta)<=min(L+,L-); soft preference',targets=requested_baseline))
    save('eta.json',dict(per_family=etas,one_gpu_generation_seconds_all_four=sum(totals) if len(totals)==4 else None,one_gpu_seconds_if_exhaust_45_math=45*etas['MATH']['seconds_per_prompt'],conditional_single_replica='1 x A800-40GB; vLLM generation and microbatch-1 hidden-state extraction sequential',full_gpu_recommendation=0 if any(x['coverage_within_frame_at_point_rate']!=True for x in etas.values()) else 1,stage0_wall_by_family_seconds=sum(x['seconds'] for x in stats.values()),max_48_prompts=48,numeric_full_prompt_cap_in_protocol=None))
    save('provenance.json',dict(source_inputs={str(x):filehash(x) for x in [PR,H,H2,W/'public-inputs.json',W/'witness.json',W/'generation-complete.json']},code={f.name:filehash(f) for f in sorted((W/'src').glob('*.py'))},generation_sha256=sha_blobs,outputs={f:filehash(W/f) for f in ('results.json','eta.json','labels.json','pairs.json','logs/tests.log')}))
    print('PASS per-family CPU summary',stats,flush=True)
if __name__=='__main__':main()
