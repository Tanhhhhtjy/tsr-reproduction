"""Independent multiplicity weights and order statistics. Checks all 66 effects and 180 matrices."""
import collections, math
import numpy as np
SEEDS = (42, 43)
PANELS = {'IFEval': 541, 'GSM8K': 600}
NAMES = {'B': 'A2_nats', 'F': 'A1_nats', 'M': 'M0', 'T': 'A1_nat158s', 'C': 'A2s', 'O': 'A1s'}
cmp0 = 'BF BM FM BT FO TF BC CM OM TM DID'.split()

def nm(i, z):
    return NAMES[i] + (str(z) if i != 'M' else '')

def interp(a, q):
    b = sorted(a)
    pos = (len(b) - 1) * q
    i = int(pos)
    return b[i] + (b[math.ceil(pos)] - b[i]) * (pos - i)

def independent(t, ds, field, draws=10000):
    n = len(t)
    dim = range(2)
    d = [r['results']['M0']['n'] if field == 'passed' else 1 for r in t]
    inp = []
    beta = []
    for k in cmp0:
        values = []
        for s in [42, 43]:

            def point(r):
                v = lambda m: int(r['results'][nm(m, s)][field])
                if k == 'DID':
                    return v('O') - v('C') + (v('B') - v('F'))
                return v(k[0]) - v(k[1])
            vals = list(map(point, t))
            values.append(vals)
            inp.append(vals)
        beta.append(values)
    cols = np.asarray(inp + [d], dtype=np.int64).T.copy()
    rng = np.random.default_rng(20261231)
    raw = []
    for i in range(0, draws, 200):
        m = min(200, draws - i)
        idx = rng.choice(n, (m, n), replace=True)
        f = np.bincount((idx + n * np.arange(m)[:, None]).ravel(), minlength=m * n).reshape(m, n)
        raw.append(f @ cols)
    a = np.vstack(raw)
    ans = {}
    for (j, k) in enumerate(cmp0):
        (x, y) = (a[:, j * 2], a[:, j * 2 + 1])

        def result(v, p):
            values = v * 100 / a[:, -1]
            b = sorted(values.tolist())

            def pct(q):
                i = (draws - 1) * q
                l = math.floor(i)
                r = math.ceil(i)
                return b[l] + (i - l) * (b[r] - b[l])
            return dict(pp=p * 100 / sum(d), ci95pp=[pct(0.025), pct(0.975)], ci975pp=[pct(0.0125), pct(0.9875)])
        o = ans[k] = {'n': n, 'denominator': sum(d), 'seeds': {}, 'average': result((x + y) / 2, (sum(beta[j][0]) + sum(beta[j][1])) / 2)}
        for (v, sv, lane) in zip((x, y), ('42', '43'), beta[j]):
            z = result(v, sum(lane))
            z['net'] = sum(lane)
            if k != 'DID':
                z.update(gain=sum((vv > 0 for vv in lane)), loss=sum((vv < 0 for vv in lane)))
            o['seeds'][sv] = z
    return ans

def comparison(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), (list(a), list(b))
        return max([comparison(a[k], b[k]) for k in a] + [0])
    if isinstance(a, list):
        assert len(a) == len(b)
        return max([comparison(x, y) for (x, y) in zip(a, b)] + [0])
    if isinstance(a, float):
        assert math.isfinite(b) and abs(a - b) < 1e-10, (a, b)
        return abs(a - b)
    assert a == b, (a, b)
    return 0

def matrix(x, y):
    a = [(str(int(u)) if type(u) == bool else str(u), str(int(v)) if type(v) == bool else str(v)) for (u, v) in zip(x, y, strict=True)]
    cats = {q for pair in a for q in pair}
    return {u: {v: a.count((u, v)) for v in cats} for u in cats}

def judge(t):
    x = t['average']['ci975pp'] + [t['seeds'][s]['pp'] for s in ('42', '43')]
    return 'A2_nat' if min(x) > 0 else 'A1_nat' if max(x) < 0 else 'UNRESOLVED'

def confirm(tbl, e, ds, draws=10000):
    errors = []
    c = {}
    mats = 0
    for k in ('ok', 'passed') if ds == 'IFEval' else ('ok', 'parsed', 'suffix95', 'gold_present'):
        y = independent(tbl, ds, k, draws)
        for code in cmp0:
            c[code, k] = y[code]
            errors.append(comparison(y[code], e['contrasts'][code][k]))
    assert set(e['transitions']) == set(cmp0) - {'DID'}
    for code in cmp0[:-1]:
        for seed in ('42', '43'):
            (old, new) = [[r['results'][nm(l, seed)] for r in tbl] for l in reversed(code)]
            f = ('ok', 'constraint') if ds == 'IFEval' else ('ok', 'parsed', 'suffix95', 'gold_present', 'result', 'branch', 'terminal')
            z = e['transitions'][code][seed]
            assert set(f) == set(z)
            for field in f:
                vec = lambda a: sum([t['strict'] for t in a], []) if field == 'constraint' else [t[field] for t in a]
                assert matrix(vec(old), vec(new)) == z[field]
                mats += 1
    v = judge(c['BF', 'ok'])
    assert v == e['decision']
    return dict(sign=v, effects=len(c), tables=mats, max_error_pp=max(errors), primary=c['BF', 'ok'])
