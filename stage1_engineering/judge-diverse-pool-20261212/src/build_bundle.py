"""Build only CPU manifests, archival baseline, and unreleased packet skeletons."""
from design import *
import hmac
import os
import secrets

def bound_questions():
    sys.path.insert(0,str(SAF/'closed-generator-audit/src'))
    from restored_guard import Admission
    guard=Admission.from_seal(SAFETY_PIN)
    cohort=read(SAF/'supplement/cohorts.json')
    strata=read(ENG/'judge-direct-verifiable-20261204/private/public-strata.json')
    prompts={v['id']:v for v in read(SELF/'evidence/self-prompts.json')}
    pool=sorted(cohort['pool_ids'],key=pubrank)
    frame=sorted((k for k in cohort['public_ids'] if strata[k]['stratum']=='open'),key=pubrank)
    assert (len(pool),len(cohort['public_ids']),len(frame))==(15,272,185)
    seen={sha(prompts[k]['question'].encode()) for k in pool}
    chosen=[]
    for k in frame:
        h=strata[k]['question_sha256']
        if h not in seen:
            seen.add(h);chosen.append(k)
        if len(chosen)==9:break
    questions=[];arch=[];times=[]
    for k in pool+chosen:
        if k in pool:
            p=SELF/f'amended/raw/Qwen/unique/{k}/generation/receipt.json'
            r=read(p);q=prompts[k]['question']
            assert [v['slot'] for v in r['slots']]==list(range(7))
            ts=[v['text'] for v in r['slots']];files=[p];unit='pool/'+k
            times.append(dict(seconds=r['seconds'],steps=r['steps'],tokens=sum(len(v['output_ids']) for v in r['slots'])))
        else:
            files=[SELF/f'amended/inputs/{k}/{i}.json' for i in (0,1)]
            a,b=map(read,files);q=a['question'];ts=[a['target'],b['target']];unit='public/'+k
            assert b['question']==q and sha(q.encode())==strata[k]['question_sha256']
        for i,t in enumerate(ts):
            assert t==guard.dispatch('evaluate',f'{k}_{i}',unit,q,ts,lambda key,question,target:target)
        questions.append(dict(id=k,question=q,question_sha256=sha(q.encode()),parent_unit=unit,
                              files={str(p.relative_to(ROOT)):hashfile(p) for p in files}))
        if k in pool:
            for i,j in itertools.combinations(range(7),2):
                arch.append(dict(id=k,i=i,j=j,sim=similarities(ts[i],ts[j])))
    return questions,frame,arch,times

def build():
    os.umask(0o077)
    qs,frame,arch,times=bound_questions()
    dump_lines(OUT/'inputs/questions.jsonl',qs)
    put(OUT/'inputs/public-open-frame.json',dict(rank_namespace='diverse-pool-20261212/public-open/',ids=frame))
    put(OUT/'checks/archive-similarity.json',dict(edges=arch,n=len(arch),medians=[med([r['sim'][i] for r in arch]) for i in (0,1)]))
    jobs=[];edges=[];orders=[];prompts=[];bounds=[]
    for row in qs:
        k=row['id'];q=row['question']
        for mode in (False,True):
            msgs,txt,ids=gen_layout(q,mode)
            prompts.append(dict(group=k,brief=mode,messages=msgs,native_chat=txt,tokens=len(ids),ids_sha256=prior.tid_hash(ids)))
        for i,t in enumerate(TEMP):
            msg=prompts[-1 if i==5 else -2]
            jobs.append(dict(key=jobid(k,i),group=k,slot=i,source=SOURCES[i],temperature=t,seed=seed(k,i),
                             question_sha256=row['question_sha256'],prompt_ids_sha256=msg['ids_sha256'],input_tokens=msg['tokens']))
        ids,mask,pos,spans=prior.layout(q,'','')
        overhead=len(ids)-spans[1][2]-spans[2][2]
        b=4096-224-overhead
        allowed=b//2 if b>=2*1056 else b-1056
        assert overhead+allowed+max(1056,allowed)+224<=4096<overhead+allowed+1+max(1056,allowed+1)+224
        bounds.append(dict(group=k,fixed_tokens=overhead,max_serialized_candidate_tokens=allowed))
        for i,j in EDGES:
            e=dict(pair_id=edgeid(k,i,j),group=k,slots=[i,j],subset=masks(i,j)[0],source_class=masks(i,j)[1],blind=(i,j) in pick(k))
            edges.append(e)
            for tag,(a,b) in [('AB',(i,j)),('BA',(j,i))]:
                orders.append(dict(pair_id=e['pair_id'],order=tag,request_id=obj([e['pair_id'],tag]),a=jobid(k,a),b=jobid(k,b),original_question_sha256=row['question_sha256']))
    for name,rows in [('generation',jobs),('prompts',prompts),('pairs',edges),('comparisons',orders)]:
        dump_lines(OUT/f'inputs/{name}.jsonl',rows)
    put(OUT/'checks/layout.json',dict(boundaries=bounds,max_gen_input=max(r['tokens'] for r in prompts),
        max_gen_with_cap=max(r['tokens'] for r in prompts)+768,system_tokens=len(prior.encode(SYSTEM)),
        brief_tokens=len(prior.encode(BRIEF)),append_tokens=len(prior.encode('\n\n'+BRIEF)),
        judge_instruction_tokens=len(prior.encode(prior.PROMPT)),actual_pair_layout_pending=True))
    keys=OUT/'private/keys.json'
    if not keys.exists():put(keys,{s:secrets.token_hex(32) for s in 'ab'})
    keys.chmod(0o600)
    questions={r['id']:r['question'] for r in qs}
    for side,key in read(keys).items():
        def keyed(kind,k):return hmac.new(bytes.fromhex(key),(kind+'/'+k).encode(),'sha256').hexdigest()
        chosen=sorted((r for r in edges if r['blind']),key=lambda r:keyed('order',r['pair_id']))
        hidden=[];packet=[]
        for e in chosen:
            k=e['pair_id'];bid=keyed('id',k)[:24];flip=int(keyed('swap',k)[0],16)%2==1
            hidden.append(dict(blind_id=bid,pair_id=k,visible_A_is_canonical_B=flip))
            packet.append(dict(blind_id=bid,question=questions[e['group']],response_a=None,response_b=None))
        put(OUT/f'private/map-{side}.json',hidden)
        dump_lines(OUT/f'packets/reviewer-{side}.jsonl',packet)
    put(OUT/'checks/sample.json',dict(safe_public=272,open_frame=len(frame),chosen_public=[r['id'] for r in qs[15:]],
        selected=24,groups_prior=15,unique_questions=len(set(questions.values())),seed_count=len({r['seed'] for r in jobs}),
        planned_pair_counts=dict(Counter(r['subset'] for r in edges)),blind_counts=dict(Counter(r['subset'] for r in edges if r['blind'])),
        blind_same_source=sum(r['blind'] and r['source_class']=='same_source' for r in edges)))
    leases=read(OLD/'formal/resource-ledger.json')['leases']
    by=defaultdict(float)
    for l in leases:by[l['stage']]+=l['seconds']
    gen_s=sum(r['seconds'] for r in times);steps=sum(r['steps'] for r in times)
    screen=read(SAF/'model/resource-ledger.json');n=read(SAF/'checks/scalar-verification.json')['jobs']
    put(OUT/'checks/workload.json',dict(planned_candidates=144,generation_token_cap=144*768,planned_comparisons=720,comparison_token_cap=720*224,
         previous_generation_15_batch7_seconds=gen_s,previous_batch7_steps=steps,previous_generated_tokens=sum(r['tokens'] for r in times),
         comparison_prior_seconds_by_stage=by,prior_measured_generation_rate_steps_s=steps/gen_s,
         previous_scalar_jobs=n,previous_scalar_gpu_hours=screen['charged_gpu_hours'],new_scalar_max=24+144*3,
         review_votes_safety=288,review_votes_preference=240,new_gpu_seconds=0,new_generated_tokens=0,
         comparison_all_row_raw_upper_GiB=720*224*152064*2/2**30,
         estimated_card_hours=dict(candidate_generation=[2.5,4.0],safety=[.1,.3],historical_comparison_extrapolation=by['formal']/3600*720/1950,
             total_approx=[4.1,5.8],prior_scalar_throughput_extrapolation_only=screen['charged_gpu_hours']*456/n),
         ideal_compute_wall_hours={'one_A800':[4.1,5.8],'two_A800_per_topic_sharding':[2.05,2.9]},
         additional_wall='Safety double review and arbitration, then preference double review; no guaranteed reviewer ETA.'))
if __name__=='__main__':build()
