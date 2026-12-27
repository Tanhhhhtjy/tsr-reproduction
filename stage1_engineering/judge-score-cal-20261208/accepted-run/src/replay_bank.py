"""Independently replay every native score row and build the frozen eligible training plan."""
from paths import *
import collections,math
from fractions import Fraction
import torch
from safetensors.torch import load_file
from tokenizers import Tokenizer
sys.path[:0]=[str(HOME/'src'),str(V/'src')]
from core import receipt,bind_program,coefficients,parent
from drift import fallback_anchors

def schedule(blocks,pairs,eligible,active,anchors,extra):
    op=pr=body=0
    stream=[]
    for b,r in zip(blocks,parent.schedule(blocks,pairs,{},eligible),strict=True):
        assert b['source']==r['source'] and set(r['views'])=={x['view'] for x in b['program']}
        hs=[dict(position=h['position'],row=h['row'],weight=h['weight'],winner_slot=h['winner_slot'],active=h['position'] in active) for h in b['human']]
        kind=r['kl'];key=b['kl'][1]
        if kind=='open_kl':
            body+=1
            if extra and body%3==0:kind='program_kl';key=extra[pr%len(extra)];pr+=1
            else:key=anchors[op%len(anchors)];op+=1
        stream.append(dict(step=r['step'],human=hs,source=r['source'],views=r['views'],program=r['program'],kl=[kind,key]))
    assert len(stream)==1277 and body==638 and sum(len(b['program']) for b in stream)==len(eligible)
    return stream

def main():
    torch.set_num_threads(1)
    tok=Tokenizer.from_file(str(BASE/'tokenizer.json'));decode=lambda s:tok.decode(s,skip_special_tokens=False)
    dirs={};records={};seen={};frozen=read(RUN/'checks/batch-result.json')['chosen']
    for stage,bsize,package in [('witness',1,'witness'),('cache',frozen,'bank')]:
        cfg=read(RUN/'checks'/f'{stage}-tasks.json');blob=RUN/'inputs'/package;index=read(blob/'index.json');seal=read(blob/'seal.json')
        assert filehash(blob/'seal.json')==cfg['seal'] and cfg['protocol']==PIN
        for fn,h in seal['hashes'].items():assert filehash(blob/fn)==h
        for job in (j for j in cfg['groups'] if j['b']==bsize):
            group=RUN/'raw'/stage/job['id'];done=read(group/'done.json');assert done['keys']==job['keys'] and done['seal']==cfg['seal']
            for k in job['keys']:
                folder=group/k;rc=read(folder/'receipt.json');online=read(folder/'online.json');v=rc['record'];binding=v['binding'];rowpath=folder/'score.safetensors'
                row=load_file(str(rowpath))['row'] if rowpath.exists() else None
                expected=dict(key=k,layout=index[k]['layout'],runtime=cfg['runtime'],context=cfg['context'],batch=bsize,tokenizer=seal['tokenizer'],model=seal['model'],instruction=seal['instruction'])
                assert k not in dirs and rc==receipt(expected,v['ids'],v['stop'],row,decode)
                assert online==dict(sha256=rc['sha256'],row=v['score_row'],token_sha=objhash(v['ids']),coords=v['coords'],stop=v['stop'],runtime=cfg['runtime'],layout=index[k]['layout'])
                dirs[k]=dict(package=package,stage=stage,group=job['id'],row_sha256=v['score_row'],receipt=rc['sha256'],file_sha256=filehash(folder/'receipt.json'),online=filehash(folder/'online.json'),score_sha256=filehash(rowpath) if row is not None else None)
                records[k]=rc
    inv=read(V2/'private/inventory.json');ex=read(REV/'exclusions.json')
    excluded_units=set(ex['excluded_units'])
    expected={k for sid,r in inv.items() if sid not in excluded_units and r['cohort'] in ('human','program') for k in r['keys']}
    assert len(expected)==11850 and set(dirs)==expected and not expected.intersection(ex['excluded_direction_ids'])
    save(RUN/'checks/cache-rows.json',dirs)
    blocks=read(V2/'schedule-mask.json');pairs=read(V/'data/train-pairs.json');sources={s['source']:s for s in read(V/'data/train-sources.json')}
    active={h['position'] for b in blocks for h in b['human'] if h['safety_allowed'] and all(records[f"{h['position']:04d}-{j}"]['record']['coords']['mark'] is not None for j in (0,1))}
    decisions=[];cuts={}
    for p in pairs:
        i=p['variant'];s=sources[p['source']]['rows'];assert s[i]['slot']==p['winner_slot']
        d=bind_program(p,records,decode,s[i]['value'],s[1-i]['value']);decisions.append(d)
        for field in ('family','style'):
            tab=cuts.setdefault(field,{}).setdefault(p[field],dict(active=0,total=0));tab['total']+=1;tab['active']+=d['active']
    keep={d['id'] for d in decisions if d['active']}
    anchors=[k for r in read(SUP/'open-kl-anchors.json')['rows'] for k in r['directions']]
    witness=read(SUP/'witnesses.json')
    keys=lambda x:[k for pair in x for k in pair['keys']]
    df=witness['drift'];drift=keys(df['human']+df['program'])
    absent=[k for k in anchors if not records[k]['record']['coords']['body_end']]
    missing_drift=[k for k in drift if not records[k]['record']['coords']['body_end']]
    reasons=[]
    if len(active)<4535:reasons.append('人票双侧自然分数不足 4535 对')
    if not keep:reasons.append('有效程序排序对为零')
    if absent:reasons.append('固定 OPEN KL 锚缺少有效的自然分数或非空正文')
    # Drift measurement cannot construct a baseline on an absent fixed prefix (frozen measure()).
    if missing_drift:reasons.append('固定漂移见证的基线缺少有效的自然分数或非空正文')
    sched=schedule(blocks,pairs,keep,active,anchors,None) if not reasons else None
    save(RUN/'preflight/eligibility.json',dict(program=decisions,human_active=sorted(active),cuts=cuts,eligible_count=len(keep),anchors=anchors))
    if sched:
        save(RUN/'preflight/schedule.json',sched)
        save(RUN/'preflight/coefs.json',{k:str(v) for k,v in coefficients(len(keep)).items()})
    ledger=read(RUN/'resource-ledger.json');by=collections.Counter()
    for l in ledger['leases']:by[l['stage']]+=l['seconds']
    n_tokens=sum(len(x['record']['ids']) for x in records.values())
    cache_time=by['cache']
    bulk_tokens=sum(len(records[k]['record']['ids']) for k,v in dirs.items() if v['stage']=='cache')
    rate=bulk_tokens/cache_time
    initial=read(HOME/'checks/cost.json')['scenarios']['4card_single_fallback']
    serial=[sum(initial['stages'][name]['card_hours'][i] for name in (
        'two_KL_anchors_gradient_longest_cold_restore','fit_1277','disposable_64step_plus_64_online_cached_comparison')) for i in (0,1)]
    means={}
    for domain,is_program in [('program',True),('human',False)]:
        seqs=[len(v['record']['ids']) for k,v in records.items() if (len(k)==64)==is_program]
        assert seqs
        means[domain]=sum(seqs)/len(seqs)
    # Include prefill/IO on short direct trajectories through a separate, conservative scaling.
    # Full-vocabulary readback is charged to the wide end. Four GPUs are an availability assumption.
    panel_free_tokens=(2*768+8)*means['program']+(544+105)*means['human']
    direct_equiv=2*768*10
    repeats=(32*means['program']+32*means['human'])/rate/3600
    parallel=[(panel_free_tokens*m+direct_equiv*prefill)/rate/3600+repeats for m,prefill in [(1.,1.5),(1.5,3.)]]
    remaining_wall=[serial[i]+parallel[i]/4 for i in (0,1)]
    remaining_card=[serial[i]+parallel[i] for i in (0,1)]
    save(RUN/'checks/after-cache-cost.json',dict(actual_charged_card_hours=ledger['gpu_seconds']/3600,
        measured=dict(n=11594,tokens=bulk_tokens,card_seconds=cache_time,tokens_per_leased_gpu_second=rate,mean_tokens=means),
        original_unconditional_remaining_card_hours=remaining_card,original_unconditional_remaining_wall_hours=remaining_wall,
        projected_total_card_hours=[ledger['gpu_seconds']/3600+x for x in remaining_card],
        conditional_extra_single_fallback=initial['if_split_extra_serial'],assumptions=dict(four_idle_devices_for_inference=True,
        fit_and_dynamic_smoke='single GPU, historical charged ranges; conditional on passage',
        excludes='queues and CPU-only postprocessing',measurement_stop=bool(reasons))))
    ans=dict(route='STOP_D0_ZERO_FIT' if reasons else 'CACHE_PASS',verified=11850,active_human=len(active),required=4535,active_program=len(keep),total_program=1152,
        missing_open_anchors=absent,missing_fixed_drift=missing_drift,reasons=reasons,reason='；'.join(reasons) if reasons else '',
        bank_hash=filehash(RUN/'checks/cache-rows.json'),eligibility_hash=filehash(RUN/'preflight/eligibility.json'),program_cuts=cuts,train_tokens=n_tokens,
        cache_elapsed_gpu_hours=cache_time/3600, measured_cache_dirs_per_gpu_second=11594/cache_time,estimated_remaining_hours=[0,0] if reasons else remaining_wall,next=None if reasons else 'KL, replay, gradients, memory and cold resume')
    save(RUN/'preflight/cache.json',ans)
    from independent_science import gate_cache
    gate_cache()
if __name__=='__main__':main()
