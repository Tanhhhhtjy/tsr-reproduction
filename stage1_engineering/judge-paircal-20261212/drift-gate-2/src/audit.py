"""Independent ID-level audit using the actual terminally sealed step records."""
from common import *
from collections import Counter
from fractions import Fraction
def audit():
    layouts=frozen(P/'inputs/train-layouts.json')
    plan=rd(EL/'plan.json'); teacher=rd(S/'anchors/teacher/index.json')
    physical=rd(OUT/'inputs/live-index.json'); labels=rd(OUT/'private/targets.json')
    sample=rd(OUT/'inputs/sample.json')
    prog={t['id']:t for t in frozen(PROG)}
    src=frozen(SAFE)
    humans={str(t['position']).zfill(4):t for b in src for t in b['human'] if t['safety_allowed']}
    ids={t['key'] for t in sample};must(len(ids)==len(sample)==64 and set(labels)==ids)
    must(set(physical)=={k+'/'+s for k in ids for s in ['AB','BA']})
    must(all(set(x)=={'input','input_sha','physical','layout'} for x in physical.values()))
    actual=set();micro=set();gradient=set();anchors=set();inputs={};events=Counter()
    def logs(f):
        inputs[rel(f)]=digest(f)
        return rd(f)
    for i in range(1,65):
        b=plan['schedule'][i-1];c=logs(S/'drift/rows'/('%04d.json'%i))
        must(c['step']==i==b['step'])
        terms=c['terms']
        for t in terms:
            events[t['stream']]+=1
            if t['stream'] in ('human','program'):actual.add(t['key'].split('/')[0])
        must([(t['stream'],t['key']) for t in terms]==
             [(e['kind'],e['key']+'/'+o) for e in b['terms'] for o in ('AB','BA')]+[tuple(b['anchor'])])
        old=logs(S/'micro/steps'/('%04d.json'%i))
        micro.update(t['key'].split('/')[0] for t in old['terms'])
    for i in plan['gradient']:
        gradient.update(t['key'].split('/')[0] for t in logs(S/'grad/gradients'/('%04d.json'%i))['terms'] if t['stream'] in ('program','human'))
    anchors={t['key'].split('/')[0] for t in teacher.values() if t['stream'] in ('program_kl','open_kl')}
    old={t['id'] for t in logs(V/'drift.json')['records']}
    old_loop={k.split('/')[0] for k in logs(RUN/'inputs/loop/index.json')}
    stress={k.split('/')[0] for t,k,n in logs(S/'grad/memory.json')['tests'] if t!='dialogue'}
    old_numeric=set(logs(EL/'numerical.json')['kind'])
    slots={z['view'] for b in src[:64] for z in b['program']}|{str(z['position']).zfill(4) for b in src[:64] for z in b['human'] if z['safety_allowed']}
    observed=dict(first64_actual=actual,first64_slots=slots,initial_micro=micro,initial_probe=old_loop,
        all_comparison_KL=anchors,old_drift=old)
    must([len(x) for x in observed.values()]==[263,296,128,32,72,32])
    def features(ks):
        return dict(key=set(ks),source={('P',prog[k]['source']) if k in prog else ('H',humans[k]['row']) for k in ks},
            question={layouts[k]['question'] for k in ks},pair={tuple(sorted(layouts[k]['targets'])) for k in ks})
    mine=features(ids)
    must(all(len(s)==64 for s in mine.values()))
    overlap={k:{f:len(listset & mine[f]) for f,listset in features(ks).items()} for k,ks in observed.items()}
    must(not any(n for checks in overlap.values() for n in checks.values()),'overlap')
    must(Counter(t['style'] for t in sample)=={'human':32,'dual_front':8,'dual_back':8,'short':8,'natural_cot':8})
    for t in sample:
        k=t['key'];gold=prog.get(k) or humans[k]
        must(t['kind']==layouts[k]['kind'] and labels[k]==gold['winner_slot'])
        must(t['source_id']==(gold['source'] if k in prog else gold['row']))
        for j,o in enumerate(['AB','BA']):
            must(t['layout'][o]==physical[k+'/'+o]['layout']==layouts[k]['layout'][j])
    # Independent rank reconstruction without inspecting cache outputs or golden slots.
    excluded=set.union(*observed.values()); ex=features(excluded)
    admitted=[];buckets={}
    for k,r in layouts.items():
        if any(feat & ex[nm] for nm,feat in features([k]).items()):continue
        style=prog[k]['style'] if k in prog else 'human'
        s='PairCal/drift-gate-2/20261213/'+r['kind']+'/'+k
        buckets.setdefault(style,[]).append((hashlib.sha256(s.encode()).hexdigest(),k))
    for group,n in [('dual_back',8),('dual_front',8),('natural_cot',8),('short',8),('human',32)]:
        used=0
        for key,k in sorted(buckets[group]):
            if any(len(vals)<len(admitted)+1 for vals in features(admitted+[k]).values()):continue
            admitted.append(k);used+=1
            if used==n:break
    must(admitted==[t['key'] for t in sample],'independent draw mismatch')
    # Preserve the sealed optimizer schedule. Validate every downstream step and rational coefficient.
    masks=rd(EL/'masks.json');active={k for k in layouts if not masks[k]}
    co=plan['coef'];must({k:Fraction(v) for k,v in co.items()}=={
        'human':Fraction(11,160),'program':Fraction(1277,5480),'open_kl':Fraction(1277,4260),
        'program_kl':Fraction(1277,4240),'dialogue':Fraction(1277,6390)})
    sequence=Counter(); scheduled=[]; prior=Counter()
    for i,(a,b) in enumerate(zip(src,plan['schedule'],strict=True),1):
        must(i==a['step']==b['step'] and a['human_divisor']==4)
        x=[[str(z['position']).zfill(4),z['weight'],z['winner_slot']] for z in a['human']
           if z['safety_allowed'] and str(z['position']).zfill(4) in active]
        x += [[z['view'],[1,1],prog[z['view']]['winner_slot']] for z in a['program'] if z['view'] in active]
        must(x==[[t['key'],t['weight'],t['winner']] for t in b['terms']])
        for t in b['terms']:
            scheduled.append(t['key']);sequence[t['kind']]+=2
        stream,k=b['anchor']
        if i%2:must([stream,k]==a['kl'] and stream=='dialogue')
        else:
            must(stream==('program_kl' if i%6==0 else 'open_kl'))
            must(k==plan['anchors'][stream][sequence[stream]%len(plan['anchors'][stream])])
        must(stream+'/'+k in teacher)
        sequence[stream]+=1
    must(len(scheduled)==len(active)==5321 and set(scheduled)==active)
    must(sequence==dict(human=9546,program=1096,open_kl=426,program_kl=212,dialogue=639))
    # Descriptive checks only after identities were fixed. No outcome enters selection.
    exposure={tag:len(v & ids) for tag,v in dict(former_gradient=gradient,former_stress=stress,former_numerical=old_numeric).items()}
    statuses=Counter(('active' if k in active else 'masked') for k in ids if k in prog)
    result=dict(program_pool_before_exclusions=1152,program_selected_status=statuses,non_exclusion_diagnostics=exposure,independent_draw_identical=True,old_status='STOP_D0_ZERO_FIT',live_direction_count=len(physical),
        overlap=overlap,checked_counts={k:len(a) for k,a in observed.items()},audited_rows=inputs,
        steps=len(src),stream_terms_first64=events,full_step_terms=sequence,plan_sha=digest(EL/'plan.json'),
        cache_seal=digest(OUT/'inputs/cache-manifest.jsonl'),selection_pin=digest(OUT/'inputs/sample.json'),
        verified=['old 64 packed update and original human-only receipts','independent redraw','labels/layouts','full safety mask & 1277 steps including KL order and rational coefficients'])
    seal('checks/isolation.json',result)
    print('selection, labels and isolation OK; 64 pairs, 128 directions, 6x4 disjointness cells; 1277 unchanged blocks')
if __name__=='__main__':audit()

