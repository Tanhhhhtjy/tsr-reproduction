"""Paired bootstrap estimators and transition tables for main, shared71 and poolcap."""
import collections, math
import numpy as np
SEEDS = (42, 43)
PANELS = {'IFEval': 541, 'GSM8K': 600}

def primary(d, den, draws=10000):
    n = len(den)
    a = np.asarray(d, dtype='i8')
    b = np.asarray(den, dtype='i8')
    assert a.shape == (2, n) and n > 0 and (min(b) > 0)
    r = np.random.Generator(np.random.PCG64(20261231))
    out = []
    for k in range(0, draws, 125):
        ix = r.integers(0, n, (min(125, draws - k), n))
        values = a[:, ix].sum(axis=2) / b[ix].sum(axis=1)
        out.append(np.vstack([values, values.mean(axis=0)]))
    mat = np.concatenate(out, axis=1)
    pt = a.sum(axis=1) / sum(den)
    return (np.r_[pt, pt.mean()].tolist(), np.quantile(mat, [0.025, 0.975], axis=1, method='linear').T.tolist())

def second(d, den, draws=10000):
    n = len(den)
    rng = np.random.default_rng(20261231)
    assert len(d) == 2 and all((len(t) == n for t in d)) and (min(den) > 0)
    cols = np.column_stack([d[0], d[1], np.add(*d), den]).astype('i8')
    results = [[], [], []]
    for i in range(0, draws, 200):
        m = min(200, draws - i)
        which = rng.choice(n, size=(m, n), replace=True) + n * np.arange(m)[:, None]
        freq = np.bincount(which.ravel(), minlength=n * m).reshape(m, n)
        x = freq @ cols
        for j in range(3):
            results[j].extend((x[:, j] / (x[:, 3] * (2 if j == 2 else 1))).tolist())

    def interp(v, q):
        k = (draws - 1) * q
        j = int(k)
        return v[j] + (k - j) * (v[min(j + 1, draws - 1)] - v[j])
    by = [sum(t) / sum(den) for t in d]
    means = by + [sum(map(sum, d)) / (2 * sum(den))]
    return (means, [[interp(sorted(values), q) for q in (0.025, 0.975)] for values in results])

def cross(d, den, draws=10000):
    (m, q) = primary(d, den, draws)
    (m2, q2) = second(d, den, draws)
    assert np.allclose(m, m2, rtol=0, atol=1e-14) and np.allclose(q, q2, rtol=0, atol=1e-14)
    parts = [dict(pp=x * 100, ci95pp=[l * 100, h * 100]) for (x, (l, h)) in zip(m, q)]
    return {'seeds': {str(s): dict(**parts[j], gained=sum((int(i > 0) for i in d[j])), lost=sum((int(i < 0) for i in d[j])), net=int(sum(d[j]))) for (j, s) in enumerate(SEEDS)}, 'average': parts[-1], 'n': len(den), 'denominator': sum(den)}

def states(rows, key):
    return [str(int(t[key])) if isinstance(t[key], bool) else t[key] for t in rows]

def transitions(left, right):
    assert len(left) == len(right)
    names = sorted(set(left) | set(right))
    a = {x: {y: 0 for y in names} for x in names}
    for (x, y) in zip(left, right):
        a[x][y] += 1
    ref = collections.Counter(zip(left, right))
    assert all((a[x][y] == ref[x, y] for x in names for y in names))
    return a

def summarize(data, ds, which, history):
    n = PANELS[ds]
    ife = ds == 'IFEval'
    base = data['M0']
    fields = ['ok', 'passed'] if ife else ['ok', 'parsed', 'suffix95', 'gold_present']
    panel = {}
    models = {}
    tr = {}
    for (name, s) in data.items():
        assert len(s) == n and [(v['key'], v['index']) for v in s] == [(v['key'], v['index']) for v in base]
        models[name] = z = dict(n=n, correct=sum((x['ok'] for x in s)))
        if ife:
            assert all((i['ok'] == all(i['strict']) and i['passed'] == sum(i['strict']) and (i['n'] == len(i['strict']) == b['n']) for (i, b) in zip(s, base)))
            z.update(passed=sum((i['passed'] for i in s)), constraints=sum((i['n'] for i in s)))
            assert z['constraints'] == 834
        else:
            z.update(parsed=sum((t['parsed'] for t in s)), unreadable=sum((not t['parsed'] for t in s)), suffix95=sum((t['suffix95'] for t in s)), gold_present=sum((t['gold_present'] for t in s)), gold_unreadable=sum((t['gold_present'] and (not t['parsed']) for t in s)), branches=dict(collections.Counter((t['branch'] for t in s))), gold_suffix95=sum((t['suffix95'] and t['gold_present'] for t in s)))
    for ab in which:
        sources = [(data[history(ab[1], s)], data[history(ab[0], s)]) for s in SEEDS]
        tr[ab] = {}
        for (seed, (a, b)) in zip(SEEDS, sources):
            cats = ['ok'] if ife else ['ok', 'parsed', 'suffix95', 'gold_present', 'result', 'branch']
            tr[ab][str(seed)] = {k: transitions(states(a, k), states(b, k)) for k in cats}
            if ife:
                flags = lambda y: [str(int(q)) for t in y for q in t['strict']]
                tr[ab][str(seed)]['constraint'] = transitions(flags(a), flags(b))
        panel[ab] = {}
        for field in fields:
            den = [x['n'] if field == 'passed' else 1 for x in base]
            diff = [[int(v[field]) - int(u[field]) for (u, v) in zip(a, b)] for (a, b) in sources]
            panel[ab][field] = x = cross(diff, den)
            if ife and field == 'passed':
                for seed in SEEDS:
                    tb = tr[ab][str(seed)]['constraint']
                    x['seeds'][str(seed)].update(instructions_gained=tb['0']['1'], instructions_lost=tb['1']['0'])
    return dict(models=models, contrasts=panel, transitions=tr)
