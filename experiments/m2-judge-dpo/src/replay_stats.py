"""CPU replay from anonymous, paired numbers. No model import or answer access."""
from collections import Counter
from pathlib import Path
import json
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recount
import scoring

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = json.loads((ROOT / 'SUMMARY.json').read_bytes())
PROTOCOL = json.loads((ROOT / 'protocol.json').read_bytes())
DATA = json.loads((ROOT / 'verification/paired-numeric.json').read_bytes())
CHECKS = ROOT / 'verification'
SEEDS = ('42', '43')


def alias(arm, seed):
    return 'M1' if arm == 'A0' else arm + 's' + seed


def columns(model):
    row = DATA['models'][model]
    x, eos = row['open_chars'], row['open_eos']
    assert len(eos) == len(x) == 459
    assert all(type(i) is int and i > 0 for i in x) and set(eos) <= {0, 1}
    details = SUMMARY['generation']['panels'][model]['counts']['open']
    assert details['n_empty'] == 0 and sum(x) == details['chars_total']
    assert eos.count(0) == details['n_truncated']
    assert sum(i > 2500 for i in x) == details['n_over']
    recount.same([float(np.mean(x)), *np.quantile(x, [.5, .9])],
                 [details[k] for k in ('mean', 'median', 'p90')])
    return [(size, bool(end and size <= 2500)) for size, end in zip(x, eos)]


def open_pairs():
    volume = {name: columns(name) for name in SUMMARY['models']}
    assert len(PROTOCOL['blind']['pairs']) == 12
    total = 0
    for judge in SUMMARY['judges']:
        # The reverse margin has already been aligned to the left model.
        pool = {}
        order_counts = Counter()
        for (left, right), values in zip(PROTOCOL['blind']['pairs'], DATA['margins'][judge], strict=True):
            rows = []
            for (a, good_a), (b, good_b), (f, r) in zip(volume[left], volume[right], values, strict=True):
                identical = f is None and r is None
                if identical:
                    assert a == b
                    gap = 0.
                    order_counts['same'] += 1
                else:
                    assert abs(f) <= 5 and abs(r) <= 5
                    gap = (f + r) / 2
                    order_counts['aligned' if f*r > 0 else 'reversed' if f*r < 0 else 'one_or_more_tie'] += 1
                raw = int(gap > 0) - int(gap < 0)
                cap = raw if good_a and good_b else int(good_a) - int(good_b)
                rows.append(dict(chars=a-b, delta=gap, raw=raw, cap=cap, identical=identical, score_valid=True))
            pool[left, right] = rows
        assert order_counts == SUMMARY['judge_readout']['judges'][judge]['order_counts']
        for group, reports in SUMMARY['open']['judges'][judge].items():
            a, b = group.split('-vs-')
            arms = [pool[alias(a, s), alias(b, s)] for s in SEEDS]
            for key, sample in [('42', arms[:1]), ('43', arms[1:]), ('mean', arms)]:
                ref = reports[key]
                direct = recount.gls([row for part in sample for row in part])
                recount.same(direct, {k:ref['counts'][k] for k in direct})
                stats = scoring.paired_stats(sample)
                for k, record in stats.items():
                    recount.same(record, {f:ref['scores'][k][f] for f in record}, f'{judge}/{group}/{key}/{k}')
                total += 1
    assert total == 36
    return total


def multiplicities(n):
    # Same resampled question indices for both seeds, including instruction denominators.
    rng = np.random.default_rng(20261231)
    table = np.zeros((10000, n), dtype=np.float64)
    for lo in range(0, 10000, 250):
        chosen = rng.integers(0, n, (250, n))
        offsets = np.arange(250)[:, None] * n
        table[lo:lo+250] = np.bincount((chosen+offsets).ravel(), minlength=250*n).reshape(250, n)
    return table


def benchmark_deltas():
    n = np.asarray(DATA['constraint_counts'])
    assert len(n) == 541 and min(n) > 0 and sum(n) == 834
    scores = {}
    for name, model in DATA['models'].items():
        iv = np.asarray(model['passed'])
        gsm = np.asarray(model['math'])
        assert np.all((0 <= iv) & (iv <= n)) and len(gsm) == 600 and set(gsm) <= {-1, 0, 1}
        observed = dict(IFEval=(iv == n).astype(int), instruction=iv, GSM8K=(gsm == 1).astype(int))
        scores[name] = observed
        ref = SUMMARY['ability']['per_model'][name]
        assert observed['IFEval'].sum() == ref['IFEval']['prompts']
        assert iv.sum() == ref['IFEval']['constraints']
        assert observed['GSM8K'].sum() == ref['GSM8K']['correct']
        assert (gsm == -1).sum() == ref['GSM8K']['unknown']
    total = 0
    second = json.loads((CHECKS / 'benchmarks-second.json').read_bytes())['deltas']
    for metric, den in [('IFEval', np.ones(541)), ('instruction', n), ('GSM8K', np.ones(600))]:
        w = multiplicities(len(den))
        denominators = w @ den
        for group, reports in SUMMARY['ability']['deltas'].items():
            a, b = group.split('-vs-')
            diff = np.array([scores[alias(a, s)][metric]-scores[alias(b, s)][metric] for s in SEEDS])
            for key, gap in zip((*SEEDS, 'mean'), (*diff, diff.mean(axis=0))):
                point = float(gap.sum()/den.sum())
                bounds = np.quantile((w @ gap)/denominators, [.025, .975]).tolist()
                for base in (reports, second[group]):
                    record = base[metric][key]
                    recount.same(point, record['point'])
                    recount.same(bounds, record['ci95'])
                total += 1
        del w
    assert total == 54
    return total


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required. Do not use Python -O.')
    assert DATA['version'] == 1 and set(DATA['models']) == set(SUMMARY['models'])
    assert PROTOCOL['statistics']['bootstrap']['draws'] == scoring.DRAWS == 10000
    assert PROTOCOL['statistics']['bootstrap']['seed'] == scoring.BOOTSEED == 20261231
    print('Open comparisons checked:', open_pairs(), flush=True)
    print('Benchmark differences checked:', benchmark_deltas(), flush=True)
