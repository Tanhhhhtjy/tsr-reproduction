"""Rebuild every development outcome from the projected per-question bit fields."""
from pathlib import Path
import collections
import json
import re
import independent
import natural
import paired

ROOT = Path(__file__).resolve().parents[1]
SEEDS = ('42', '43')
BRANCHES = ('parsed', 'conflicting_explicit_answer', 'illegal_ending',
            'suffix_longer_than_95', 'tail_punctuation_or_operator',
            'time_ratio_or_fraction', 'uncertainty_or_connector')
POLICIES = {
    'main': ('21 10 20', {'1':'A1','2':'A2','0':'M0'}),
    'shared71': ('21 10 20', {'1':'A1_71','2':'A2_71','0':'M0'}),
    'poolcap': ('FC FM FO CM OM TC FT TM TO',
                {'F':'A2_nat','C':'A2','T':'A2_nat125','O':'A1','M':'M0'}),
}

def load(f):
    return json.loads(f.read_text(encoding='utf-8'))

def decode(i, ds, s):
    if ds == 'IFEval':
        assert re.fullmatch('[01]+', s)
        bits = [b == '1' for b in s]
        return dict(key=i,index=i,n=len(bits),strict=bits,passed=sum(bits),ok=all(bits))
    assert re.fullmatch('[01]{4}[0-6]', s)
    ok, parsed, hit, caveat = [c == '1' for c in s[:4]]
    why = BRANCHES[int(s[4])]
    assert (not ok or parsed) and parsed == (why == 'parsed')
    return dict(key=i,index=i,ok=ok,parsed=parsed,branch=why,gold_present=hit,
                terminal='caveat' if caveat else 'other', suffix95=(why == BRANCHES[3]),
                result='unparsed' if not parsed else 'correct' if ok else 'wrong')

def panel(ds):
    n = natural.PANELS[ds]
    out = {}
    for g in (*POLICIES, 'a1nat'):
        root = ROOT / g / 'scores'
        names = load(root / (ds+'-columns.json'))
        assert len(names) == (5 if g == 'main' else 4) and not set(names) & set(out)
        records = (root/(ds+'.jsonl')).read_text().splitlines()
        assert len(records) == n
        for i, line in enumerate(records):
            idx, *values = json.loads(line)
            assert idx == i
            for model, x in zip(names, values, strict=True):
                out.setdefault(model, []).append(decode(i,ds,x))
    assert len(out) == 17
    return out

def main_ability(ds, result, data):
    """Preserve the original fraction units. The other reports are in percentage points."""
    models, contrasts = {}, {}
    for name,z in result['models'].items():
        n = z['n']
        m = models[name] = dict(n=n, correct=z['correct'], rate=z['correct']/n)
        if ds == 'IFEval':
            m.update(passed=z['passed'],constraints=834,strict_constraint=z['passed']/834)
        else:
            m.update(parsed=z['parsed'],coverage=z['parsed']/n,unknown=z['unreadable'],
                     upper=(z['correct']+z['unreadable'])/n,branches=z['branches'],
                     terminals={tag:dict(collections.Counter(x['terminal'] for x in data[name]
                                 if x['result']==tag)) for tag in ('correct','unparsed','wrong')})
    for arm in ('1','2'):
        group = contrasts[arm] = {}
        for metric in ('ok','passed' if ds=='IFEval' else 'parsed'):
            e = result['contrasts'][arm+'0'][metric]
            def row(q):
                rec = dict(n=e['n'], denominator=e['denominator'], point=q['pp']/100,
                           ci95=[v/100 for v in q['ci95pp']])
                if 'gained' in q:
                    rec.update(gained=q['gained'],lost=q['lost'])
                return rec
            group[metric] = dict(average=row(e['average']),
                                 seeds={s:row(z) for s,z in e['seeds'].items()})
    return dict(models=models,against_M0=contrasts)

def rebuild():
    counts = {k:dict(effects=0,matrices=0,max_error_pp=0.0) for k in (*POLICIES,'a1nat')}
    decisions = {}
    for ds in natural.PANELS:
        data = panel(ds)
        for g,(names,types) in POLICIES.items():
            def history(k,s):
                name = types[k]
                return name if name=='M0' else f'{name}s{s}'
            relevant = {history(k,s):data[history(k,s)] for k in types for s in SEEDS}
            r = paired.summarize(relevant,ds,names.split(),history)
            if g == 'main':
                main = r['contrasts']
                target = load(ROOT/g/'verification/ability.json')
                err = 100*independent.comparison(main_ability(ds,r,data),target[ds])
            else:
                exp = load(ROOT/g/'verification/effects.json')['panels'][ds]
                if g=='shared71':
                    for ab,fields in r['contrasts'].items():
                        for key in ('ok','passed' if ds=='IFEval' else 'parsed'):
                            old = main[ab][key]
                            gl = [[old['seeds'][s]['gained'],old['seeds'][s]['lost']] for s in SEEDS]
                            fields[key]['full_pool'] = dict(**old['average'],gain_loss_by_seed=gl)
                err = independent.comparison(r,exp)
            item = counts[g]
            item['effects'] += sum(len(x) for x in r['contrasts'].values())
            item['matrices'] += sum(len(y) for x in r['transitions'].values() for y in x.values())
            item['max_error_pp'] = max(item['max_error_pp'],err)
            if g=='main':
                # Additional matrices in the original-cap group are derived from the same rows.
                golden = load(ROOT/g/'verification/derived.json')[ds]
                independent.comparison(r,golden)
        sub = {m:data[m] for m in set(natural.models()) | set(natural.HIST)}
        tab = [dict(results={k:v[i] for k,v in sub.items()}) for i in range(natural.PANELS[ds])]
        r = natural.panel(sub,ds)
        expected = load(ROOT/'a1nat/verification/effects.json')
        err = independent.comparison(r,expected['panels'][ds])
        check = independent.confirm(tab,r,ds)
        decisions[ds] = check['sign']
        item = counts['a1nat']
        item['effects'] += check['effects']
        item['matrices'] += check['tables']
        item['max_error_pp'] = max(item['max_error_pp'],err,check['max_error_pp'])
        item[ds] = check['primary']['average']
    assert natural.joint(decisions)==expected['route']=='UNRESOLVED'
    assert counts['a1nat']['effects']==66 and counts['a1nat']['matrices']==180
    return counts
