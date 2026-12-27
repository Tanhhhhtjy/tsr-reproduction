"""Full reachable chain estimate; technical interruptions never reset the resource clock."""
from shared import *
from statistics import mean

def ledger(root=None):
    root=F if root is None else root
    leases=[read(p) for p in sorted((root/'leases').glob('*.json'))];used=0.
    for r in leases:
        used+=r['charged_seconds'] if r.get('end') else max(r.get('last_charged_seconds',0.),time.monotonic()-r['start_monotonic'])
    return dict(protocol=PIN,leases=leases,gpu_seconds=used,cap_seconds=28800,API_calls=0,USD=0)
def estimate(p,used,done,counts,rates,fit_remaining=None):
    budget=p['budget'];cost=budget['components_seconds'];measured=0.;fallback=0.
    for stage,(_,n,rep) in GENERATIONS.items():
        if stage in done:continue
        todo=n+rep-counts.get(stage,0)
        if not 0<=todo<=n+rep:raise ValueError('bad request cursor')
        group='dialogue' if stage=='dialogue' else ('raw' if stage in ('raw-held','prefix') else 'adapter')
        if group in rates:measured+=rates[group]*todo
        else:fallback+=todo*(12 if group=='dialogue' else budget['estimated_grade_seconds_per_request'])
    if 'fit' not in done:
        if fit_remaining is None:fallback+=sum(cost[k] for k in ('measured_prior_joint_fit','program_live_BT_extra_2_seconds_per_direction','longer_dialogue_KL_allowance'))
        else:measured+=fit_remaining
    # Measure new streams as soon as receipts exist. Until smoke the frozen
    # fallback components already include their original conservative allowances.
    smoke_complete=fit_remaining is not None or 'fit' in done
    overhead=cost['misc_load_anchor_prefill_smoke_restore_io']
    overhead*=len([s for s in ORDER if s not in done])/len(ORDER)
    left=(1.1*measured+(1.1 if smoke_complete else 1.)*fallback+overhead+budget['reserve_s'])
    return dict(used_s=used,measured_remaining_s=measured,fallback_compute_s=fallback,overhead_s=overhead,margin_fraction=.1,release_s=budget['reserve_s'],remaining_upper_s=left,projected_total_s=used+left,eligible=used+left<=28800)
def projected_fit(first):
    if not (F/'smoke/peak.json').exists():return None
    plan=read(F/'inputs/smoke-plan.json');blocks=read(F/'inputs/blocks.json');obs=[]
    for f in (F/'smoke/steps-smoke').glob('*/receipt.json'):obs.append(read(f))
    if not obs:return None
    quart={plan['bins'][str(o['step'])]:o['timing']['human'] for o in obs if o['step'] in plan['quartiles']}
    assert len(quart)==4
    pro=mean(o['timing']['program'] for o in obs if blocks[o['step']-1]['program'])
    kl={};lengths={}
    for o in obs:
        k=o['terms'][-1];kl.setdefault(k['kind'],[]).append((k['rows'],o['timing'][k['kind']]))
    dia=read(F/'inputs/dialogue.json')
    # Length-sensitive dialogue fit, anchored by observed first/last lengths and fixed setup.
    times=kl['dialogue'];slope=0.
    if len({n for n,v in times})>=2:
        avg_n=mean(n for n,v in times);avg_v=mean(v for n,v in times)
        slope=max(0.,sum((n-avg_n)*(v-avg_v) for n,v in times)/sum((n-avg_n)**2 for n,v in times))
    intercept=max(0.,mean(v-slope*n for n,v in times))
    io=mean(o['update_and_io'] for o in obs if o['updated']);check=read(F/'smoke/checkpoint-time.json')['seconds']
    cost=0.
    for b in blocks[first:]:
        k,key=b['kl'];v=intercept+slope*len(dia[key]['target']) if k=='dialogue' else mean(x[1] for x in kl['score'])
        cost+=quart[plan['bins'][str(b['step'])]]+bool(b['program'])*pro+v+io+(check if b['step'] in (1,1277) or b['step']%64==0 else 0)
    return cost
def forecast(spent):
    done={s for s in ORDER if (F/'decisions'/(s+'.json')).exists()};counts={};rates={}
    for stage in GENERATIONS:
        files_=list(output_dir(stage).glob('*/receipt.json'));counts[stage]=len(files_)
        if len(files_)>=8:
            group='dialogue' if stage=='dialogue' else 'raw' if stage in ('raw-held','prefix') else 'adapter'
            sealpath=F/'checks'/(stage+'-seal.json')
            if sealpath.exists():rates[group]=read(sealpath)['request_seconds']/counts[stage]
            else:
                # Recent measured receipts, across both resumed and uninterrupted work.
                recent=sorted(files_,key=lambda f:f.stat().st_mtime_ns)[-32:]
                rates[group]=mean(read(f)['elapsed'] for f in recent)
    first=max((int(f.parent.name) for f in (F/'checkpoints').glob('[0-9]*/commit.json')),default=0)
    detail=F/'working/fit/progress.json'
    if detail.exists():
        live=read(detail)
        lease=F/'leases'/(live['lease']+'.json')
        if lease.exists() and not read(lease).get('end'):first=max(first,live.get('step',0))
    return estimate(protocol(),spent,done,counts,rates,projected_fit(first))


def storage_admission(root):
    # Bound the normal remaining archive before starting a lease. Count only
    # committed artifacts against this planned footprint; abandoned scratch needs real free space.
    import shutil
    vocab=152064
    steps=1277
    checkpoint_count=2+steps//64
    grade_rows=protocol()['budget']['model_scoring_calls_full']*10
    dialogue_rows=24*384
    training_rows=2*5105+2*768+639*384+638
    smoke_rows=(len(range(16))+3)*(384+10)
    teacher_rows=dialogue_rows+24
    archive_bytes=(grade_rows+dialogue_rows+teacher_rows+training_rows+smoke_rows)*vocab*4
    optimizer_and_params=(checkpoint_count+2)*12582912*12
    metadata_bytes=2**30
    upper=archive_bytes+optimizer_and_params+metadata_bytes
    written=sum(p.stat().st_size for d in ('raw','steps','checkpoints','teacher','smoke')
                for p in (root/d).rglob('*') if p.is_file() and p.suffix in ('.safetensors','.pt') and not any(x.startswith(('replay-','.pending')) for x in p.parts))
    free=shutil.disk_usage(root).free
    return dict(worst_normal_path_bytes=upper,eligible=free>=max(0,upper-written),free_bytes=free,committed_artifact_bytes=written)
