"""Natural-pool policy contrasts. Direct index aggregation and pointwise identities."""
import collections, math
import numpy as np
SEEDS = (42, 43)
PANELS = {'IFEval': 541, 'GSM8K': 600}
HIST = ('M0', 'A1s42', 'A1s43', 'A2s42', 'A2s43', 'A2_nats42', 'A2_nats43')

def actor(a, seed):
    assert seed in SEEDS
    return {1: 'A1_nat', 2: 'A1_nat158'}[int(a)] + f's{seed}' if int(a) else 'M0'

def arms():
    return (1, 2)

def models():
    return ['M0'] + [actor(a, s) for a in arms() for s in SEEDS]
CODES = {'B': 'A2_nat', 'F': 'A1_nat', 'T': 'A1_nat158', 'M': 'M0', 'C': 'A2_cap2500', 'O': 'A1_cap'}

def history(code, seed):
    return {'M': 'M0', 'C': f'A2s{seed}', 'O': f'A1s{seed}', 'B': f'A2_nats{seed}', 'F': actor(1, seed), 'T': actor(2, seed)}[code]

def battles():
    return ('BF', 'BM', 'FM', 'BT', 'FO', 'TF', 'BC', 'CM', 'OM', 'TM', 'DID')

def direction(e):
    (lo, hi) = e['average']['ci975pp']
    seed = [e['seeds'][str(i)]['pp'] for i in SEEDS]
    if lo > 0 and min(seed) > 0:
        return 'A2_nat'
    if hi < 0 and max(seed) < 0:
        return 'A1_nat'
    return 'UNRESOLVED'

def joint(d):
    (a, b) = [d[k] for k in PANELS]
    if a == b:
        return a + '_BOTH' if a != 'UNRESOLVED' else a
    if a == 'UNRESOLVED':
        return 'GSM8K_ONLY_' + b
    if b == 'UNRESOLVED':
        return 'IFEval_ONLY_' + a
    return 'TRADEOFF'

def counts(x):
    return dict(sorted(collections.Counter((str(i) for i in x)).items()))

def tr(a, b):
    assert len(a) == len(b)
    key = lambda s: str(int(s)) if isinstance(s, bool) else str(s)
    z = collections.Counter(((key(i), key(j)) for (i, j) in zip(a, b)))
    cats = sorted({c for tup in z for c in tup})
    return {i: {j: z[i, j] for j in cats} for i in cats}

def shifts(data, ds):
    n = PANELS[ds]
    ids = [(t['key'], t['index']) for t in data['M0']]
    assert len(ids) == len(set(ids)) == n and set(data) == set(models()) | set(HIST)
    total = {}
    trans = {}
    ife = ds == 'IFEval'
    for (who, a) in data.items():
        assert [(t['key'], t['index']) for t in a] == ids
        z = total[who] = dict(correct=sum((int(t['ok']) for t in a)), n=n)
        if ife:
            for (old, t) in zip(data['M0'], a, strict=True):
                assert old['n'] == t['n'] == len(t['strict'])
                assert t['ok'] == all(t['strict']) and sum(t['strict']) == t['passed']
            z.update(passed=sum((t['passed'] for t in a)), constraints=sum((t['n'] for t in a)))
            assert z['constraints'] == 834
        else:
            for (old, t) in zip(data['M0'], a, strict=True):
                assert t['suffix95'] == (t['branch'] == 'suffix_longer_than_95')
                assert t['result'] == ('unparsed' if not t['parsed'] else 'correct' if t['ok'] else 'wrong')
            z.update(parsed=sum((t['parsed'] for t in a)), unparsed=sum((not t['parsed'] for t in a)), suffix95=sum((t['suffix95'] for t in a)), gold_present=sum((t['gold_present'] for t in a)), unparsed_gold=sum((t['gold_present'] and (not t['parsed']) for t in a)), suffix_gold=sum((t['gold_present'] and t['suffix95'] for t in a)), reasons=counts((t['branch'] for t in a)))
    for code in battles():
        if code == 'DID':
            continue
        trans[code] = {}
        for seed in SEEDS:
            (a, b) = [data[history(k, seed)] for k in code[::-1]]
            fields = ['ok'] if ife else ['ok', 'result', 'parsed', 'suffix95', 'gold_present', 'branch', 'terminal']
            trans[code][str(seed)] = {k: tr([x[k] for x in a], [x[k] for x in b]) for k in fields}
            if ife:
                trans[code][str(seed)]['constraint'] = tr([v for t in a for v in t['strict']], [v for t in b for v in t['strict']])
    return (total, trans)

def unpack(v, den, draws=10000):
    names = battles()
    N = len(den)
    d = np.array(den, 'int64')
    assert N and np.min(d) > 0 and (len(v) == len(names))
    c = np.array([v[k] for k in names], dtype='int64')
    assert c.shape == (len(names), 2, N)

    def check(f):
        b = lambda k: f[names.index(k)]
        assert np.array_equal(b('BF'), b('BT') + b('TF'))
        assert np.array_equal(b('DID'), b('BC') - b('FO'))
        assert np.array_equal(b('BF'), b('BM') - b('FM'))
    check(c)

    def pack(num, bottom):
        check(num)
        both = np.concatenate([2 * num, num[:, 0:1] + num[:, 1:2]], axis=1)
        return both * 50.0 / bottom
    est = pack(c.sum(axis=-1), d.sum())
    rng = np.random.Generator(np.random.PCG64(20261231))
    boot = np.empty((len(names), 3, draws), dtype='f8')
    for start in range(0, draws, 100):
        ids = rng.integers(0, N, (min(100, draws - start), N), dtype=np.int64)
        boot[:, :, start:start + len(ids)] = pack(c[:, :, ids].sum(axis=-1), d[ids].sum(axis=1))
    q = np.quantile(boot, [0.025, 0.975, 0.0125, 0.9875], axis=-1, method='linear')
    results = {}
    for (j, k) in enumerate(names):
        rec = [dict(pp=float(est[j, i]), ci95pp=q[:2, j, i].tolist(), ci975pp=q[2:, j, i].tolist()) for i in range(3)]
        for i in range(2):
            rec[i]['net'] = int(c[j, i].sum())
            if k != 'DID':
                rec[i].update(gain=int((c[j, i] > 0).sum()), loss=int((c[j, i] < 0).sum()))
        results[k] = dict(n=N, denominator=int(d.sum()), seeds={'42': rec[0], '43': rec[1]}, average=rec[-1])
    return results

def panel(data, ds, draws=10000):
    (tab, trn) = shifts(data, ds)
    out = {c: {} for c in battles()}
    for k in ('ok', 'passed') if ds == 'IFEval' else ('ok', 'parsed', 'suffix95', 'gold_present'):
        den = [t['n'] if k == 'passed' else 1 for t in data['M0']]
        score = {name: np.array([[t[k] for t in data[history(name, seed)]] for seed in SEEDS], dtype='i8') for name in CODES}
        diff = {q: score[q[0]] - score[q[1]] for q in battles() if q != 'DID'}
        diff['DID'] = score['B'] - score['C'] - (score['F'] - score['O'])
        chunk = unpack(diff, den, draws)
        for z in chunk:
            out[z][k] = chunk[z]
    return dict(models=tab, contrasts=out, transitions=trn, decision=direction(out['BF']['ok']))
