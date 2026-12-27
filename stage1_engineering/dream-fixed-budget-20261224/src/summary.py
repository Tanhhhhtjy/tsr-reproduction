from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_local import *
x=rd('checks/conditional.json');check=rd('checks/independent.json');stress=rd('checks/stress.json');paired=rd('checks/simultaneous.json')
assert check['verified'] and check['result']==sha(R/'checks/conditional.json')
assert x['binding']==sha(R/'checks/binding.json') and x['reference']==311 and x['n']==459
assert x['script']==sha(R/'src/results.py')
assert x['primary_tiers']==['A','B']and x['tail_cutoff']==40
assert paired['counts_sha']==sha(R/'checks/simultaneous-rows.json')
assert paired['n']==459 and 0.02<paired['p_post_hoc']<.03
assert sha(R/'src/verify.py')==check['script']==rd('checks/compatibility.json')['after']
for k in ['A','B','B2']:
    w=rd('checks/weights-'+k+'.json')
    assert all(status==0 for y in w['solutions'].values()for status,n in y['solver'])
    assert check['mode'][k]['excluded_from']==x['cases'][k]['first_integer_excluded']
bounds={k:v['first_integer_excluded']for k,v in x['cases'].items()}
score=rd('checks/reuse.json')['info']
old=rd('../dream-lazy-pairs-20261224/summary.json')
assert old['totals']['future_required_by_lazy']==score['new_on_both']
assert score['incremental_on_both']==sum(v['incremental']for v in score['rounds'])
assert score['new_saving_full']-score['old_saving_full']==score['incremental_on_both']
s=dict(status='ARCHIVE_SENSITIVITY_ONLY',route='NO_REPEAT_FOR_THE_SAME_SPLIT',scope='459 fixed prompt sets, uniform 3+4 independent slot subsets, assignment direction randomized equally. No unlabeled answer is counted as newly adjudicated.',
    H=x['counts']['H_hit'],T=x['counts']['T_hit'],n=x['n'],without_assumptions=x['unconditional'],conditional_strict_upper=bounds,
    upper_excess_in_points={k:(v-x['reference'])*100/x['n'] for k,v in bounds.items()},
    qualification='A assumes a random review tail, stable answers to the review and independent questions. B adds marginally exchangeable top slots. B2 is a sensitivity check. None certifies generalization.',
    length_imbalance=paired,conditional_distortion=stress['conditional_distortion'],tests=sum(v['checked_exact_inequalities'] for v in check['mode'].values()),
    increment_over_legacy_replay=score,unchanged_earlier_decisions=True,resources=x['new_calls'],
    pins={str(p.relative_to(R)):sha(p) for p in sorted((R/'checks').glob('*.json'))})
print(save('summary.json',s),s['tests'],s['conditional_strict_upper'],s['upper_excess_in_points'])
