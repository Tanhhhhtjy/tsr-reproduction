"""Sensitivity only. Enumerate unseen grades without assigning an observed value."""
from itertools import product
from validation import boot_paired
from route import retention


def compare(ordered_ids, grades, key, arm):
    indexed = {label:{r['i']:int(r[key]) for r in records} for label,records in grades.items()}
    unknown = [(label,i) for label in ('B0',arm) for i in ordered_ids if i not in indexed[label]]
    assert len(set(i for _,i in unknown)) <= 1
    options = []
    for bits in product((0,1), repeat=len(unknown)):
        sides = {label:values.copy() for label,values in indexed.items()}
        for (label,i), value in zip(unknown,bits):
            sides[label][i] = value
        values = boot_paired(*[[sides[label][i] for i in ordered_ids] for label in ('B0',arm)])
        options.append(dict(unobserved=list(bits),**values))
    return dict(missing_order=unknown,scenarios=options)


def bound_results(arm, checks, complete, ordered_ids):
    assert set(complete) == {'GSM8K'} and len(ordered_ids) == len(set(ordered_ids)) == 200
    fields = {k:compare(ordered_ids,checks['IFEval']['grades'],k,arm) for k in ('ok','empty','refusal')}
    decisions = set()
    for ok, empty, refusal in product(*(v['scenarios'] for v in fields.values())):
        row = dict(**ok,empty_gain_lo=empty['lo'],refusal_gain_lo=refusal['lo'])
        decisions.add(retention(dict(IFEval=row,**complete)))
    return dict(benchmark='IFEval',paired_denominator=200,seed=20261123,replicates=1000,
                methodology='All binary completions, using the locked draw indices. The joint cross-product is a conservative superset.',
                unknowns=fields,possible_decisions=sorted(decisions),
                progression_impossible='pass' not in decisions)
