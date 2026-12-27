"""Sidecar for independent boundary recaps, ETA, and safe unattended handoff."""
from paths import *
import subprocess,collections,shutil,signal
from fractions import Fraction
def manifest_check():
    freeze=read(RUN/'checks/launch-freeze.json');old=read(RUN/'checks/accepted-before-launch.json')
    expected=dict(old,launch_allowed=True)
    assert read(REV/'protocol-supplement.json')==read(RUN/'protocol-final.json')==expected
    assert filehash(REV/'protocol-supplement.json')==filehash(RUN/'protocol-final.json')==PIN==freeze['final_protocol']
    p=ROOT/freeze['acceptance_file'];sec=p.read_text().split('## '+freeze['acceptance_section'])[-1]
    assert all(h in sec for h in freeze['accepted_snapshots']);assert spec()['gates']==expected['effective_gates']
    assert len(read(SUP/'cohorts.json')['public_ids'])==272 and len(read(SUP/'cohorts.json')['pool_ids'])==15
    assert len(read(REV/'closed-directions.json')['eval_only_direction_ids'])==768
    training={k for u,r in read(V2/'private/inventory.json').items() if r['cohort'] in ('human','program') and u not in set_dropped for k in r['keys']}
    w=read(SUP/'witness-keys.json')
    assert len(training)==11850 and all(set(x)<=training for x in w.values())
    assert [len(w[k]) for k in ('batch','openKL','drift','replay')]==[256,96,64,64]
    return dict(accepted=True,pin=PIN,allowed_training=len(training),witnesses={k:len(v) for k,v in w.items()},gates_unchanged=True,other_inputs=expected['availability'])
def batch_check():
    cfg=read(RUN/'checks/witness-tasks.json');selected=read(RUN/'checks/batch-result.json');raw=RUN/'raw/witness';banks={}
    for j in cfg['groups']:
        b=j['b']
        if (raw/f'oom-B{b}.json').exists():continue
        group=raw/j['id'];idx=read(group/'done.json')
        assert idx['keys']==j['keys']
        for k in j['keys']:
            rr=read(group/k/'receipt.json');v=rr['record'];bd=v['binding'];assert objhash(v)==rr['sha256']
            banks.setdefault(b,{})[k]=(bd['model'],bd['tokenizer'],bd['layout'],bd['instruction'],v['ids'],v['stop'],v['coords'])
    expect=set(read(SUP/'witness-keys.json')['batch']);assert set(banks[1])==expect
    counts={}
    for b in (2,4,8):
        if b not in banks:counts[str(b)]=None
        else:
            assert set(banks[b])==expect
            counts[str(b)]=sum(banks[1][k]==banks[b][k] for k in expect)
    chosen=max([1]+[int(k) for k,v in counts.items() if v is not None and v>=254])
    assert counts==selected['matched'] and chosen==selected['chosen']
    return dict(chosen=chosen,compared=counts,required=254,denominator=256,correct=True)
def price():
    data=read(HOME/'checks/cost.json');out={}
    for name,v in data['scenarios'].items():
        by={k:dict(q) for k,q in v['stages'].items()}
        for stage,old,new in [('cache_rest_12258',12258,11594),('public_287_plus_4',582,552),('pool_112',112,105)]:
            for a in ('wall_hours','card_hours'):by[stage][a]=[n*new/old for n in by[stage][a]]
        out[name]={a:[sum(x[a][i] for x in by.values()) for i in (0,1)] for a in ('wall_hours','card_hours')}
    return out
set_dropped=set(read(REV/'exclusions.json')['excluded_units'])
def main(loop):
    check=manifest_check();save(RUN/'checks/final-launch-validation.json',check);prices=price();save(RUN/'checks/cost-adjusted.json',prices)
    while True:
        path=RUN/'checks/batch-result.json'
        if path.exists() and not (RUN/'checks/independent-batch.json').exists():save(RUN/'checks/independent-batch.json',batch_check())
        prog=read(RUN/'progress.json');summary=read(RUN/'summary.json')
        rate={}
        for s in (RUN/'stages').glob('*.json'):
            item=read(s);out=RUN/'stage-evidence'/s.stem
            if (out/'stage.json').exists():continue
            out.mkdir(exist_ok=True,parents=True)
            for f in ['resource-ledger.json','summary.json','REPORT.md','checks/independent.json']:
                if (RUN/f).exists():shutil.copyfile(RUN/f,out/Path(f).name)
            save(out/'stage.json',item)
        if (RUN/'preflight/cache.json').exists():
            c=read(RUN/'preflight/cache.json');rate=dict(cache_dirs_per_gpu_second=c['measured_cache_dirs_per_gpu_second'],cache_actual_gpu_hours=c['cache_elapsed_gpu_hours'],remaining_estimate_hours=c['estimated_remaining_hours'])
        save(RUN/'eta.json',dict(at=utc(),stage=prog['stage'],seconds_remaining_stage=prog.get('stage_remaining_seconds'),qualified_four_gpu_initial=prices['4card_qualified_batch'],single_batch_four_gpu_initial=prices['4card_single_fallback'],after_cache=rate))
        if not loop or summary['terminal']:return
        time.sleep(12)
if __name__=='__main__':main('--watch' in sys.argv)
