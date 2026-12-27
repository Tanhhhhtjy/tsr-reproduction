"""Post-hoc analysis of B1 public-validation errors; no new model calls."""
from collections import Counter, defaultdict
from hashlib import sha256
import gzip
import json
import math
from pathlib import Path
import statistics

ROOT = Path('/mnt/kcl/tjy/projects/tsr')
ENG = ROOT / 'engineering/judge-b1-20261123'
OUT = ROOT / 'analysis/judge-b1-20261123'


def read_jsonl(path):
    with path.open() as f:
        return [json.loads(line) for line in f]


def read_gz_jsonl(path):
    with gzip.open(path, 'rt') as f:
        return [json.loads(line) for line in f]


def preferred(a, b, flip):
    # A/B are presentation positions. Map the preferred position back to original response IDs.
    if a == b:
        return 0
    if flip:
        return 2 if a > b else 1
    return 1 if a > b else 2


def summarize_lengths(rows, chosen_key):
    diffs = [r['chosen_length'] - r['rejected_length'] for r in rows]
    n = len(diffs)
    return {
        'n': n,
        'chosen_longer_fraction': sum(d > 0 for d in diffs) / n,
        'chosen_shorter_fraction': sum(d < 0 for d in diffs) / n,
        'equal_fraction': sum(d == 0 for d in diffs) / n,
        'mean_char_diff': statistics.fmean(diffs),
        'median_char_diff': statistics.median(diffs),
    }


def error_analysis(arm, preference, directed):
    records = []
    for row, item in preference.items():
        path = ENG / 'formal/public' / arm / f'{row}.json'
        if not path.exists():
            continue
        r = json.loads(path.read_bytes())
        original_winner = r['winner']
        a, b, c, d = r['logits']
        p0 = preferred(a, b, False)
        p1 = preferred(c, d, True)
        consistent = r['agreement']
        final_prediction = r['prediction']
        assert final_prediction == original_winner or final_prediction in (0, 1, 2)
        category = 'flip' if consistent == 0 else ('correct_both' if final_prediction == original_winner else 'wrong_both')
        records.append(dict(
            row=row,
            category=category,
            correct=final_prediction == original_winner,
            consistent=consistent,
            final_prediction=final_prediction,
            original_winner=original_winner,
            preferred_0=p0,
            preferred_1=p1,
            margin=r['margin'],
            abs_margin=abs(r['margin']),
            z_ab=statistics.fmean(v['z_ab'] for v in r['orders']),
            winner_length=r['winner_length'],
            abs_preference=r['abs_preference'],
            multiturn=r['multiturn'],
            winner_len=item['response_' + str(original_winner)].__len__(),
            loser_len=item['response_' + str(3 - original_winner)].__len__(),
            preferred_longer_0=(0.5 if p0 == 0 else (item['response_' + str(p0)].__len__() > item['response_' + str(3 - p0)].__len__())),
            preferred_longer_1=(0.5 if p1 == 0 else (item['response_' + str(p1)].__len__() > item['response_' + str(3 - p1)].__len__())),
        ))
    assert len(records) == 290, (arm, len(records))
    groups = {}
    for category in ('correct_both', 'wrong_both', 'flip'):
        subset = [r for r in records if r['category'] == category]
        if not subset:
            continue
        groups[category] = {
            'n': len(subset),
            'fraction': len(subset) / len(records),
            'mean_abs_margin': statistics.fmean(r['abs_margin'] for r in subset),
            'median_abs_margin': statistics.median(r['abs_margin'] for r in subset),
            'mean_z_ab': statistics.fmean(r['z_ab'] for r in subset),
            'winner_longer_fraction': statistics.fmean(r['winner_len'] > r['loser_len'] for r in subset),
            'preferred_longer_fraction_orders': statistics.fmean(
                (r['preferred_longer_0'] + r['preferred_longer_1']) / 2 for r in subset
            ),
            'median_winner_minus_loser_chars': statistics.median(r['winner_len'] - r['loser_len'] for r in subset),
        }
    # Strata relevant to the remaining failure mode.
    strata = {}
    for name, predicate in {
        'winner_longer': lambda r: r['winner_len'] > r['loser_len'],
        'winner_shorter': lambda r: r['winner_len'] < r['loser_len'],
        'single_turn': lambda r: not r['multiturn'],
        'multi_turn': lambda r: r['multiturn'],
        'weak_preference_1': lambda r: r['abs_preference'] == 1,
        'medium_preference_2': lambda r: r['abs_preference'] == 2,
        'strong_preference_3': lambda r: r['abs_preference'] == 3,
    }.items():
        subset = [r for r in records if predicate(r)]
        strata[name] = {
            'n': len(subset),
            'accuracy': statistics.fmean(r['correct'] for r in subset),
            'both_order_consistency': statistics.fmean(r['consistent'] for r in subset),
            'flip_fraction': statistics.fmean(r['category'] == 'flip' for r in subset),
            'preferred_longer_fraction_orders': statistics.fmean(
                (r['preferred_longer_0'] + r['preferred_longer_1']) / 2 for r in subset
            ),
        }
    return {
        'overall': {
            'accuracy': statistics.fmean(r['correct'] for r in records),
            'both_order_consistency': statistics.fmean(r['consistent'] for r in records),
            'mean_abs_margin': statistics.fmean(r['abs_margin'] for r in records),
        },
        'by_error_category': groups,
        'by_stratum': strata,
    }


def main():
    OUT.mkdir(exist_ok=True)
    preference_list = read_gz_jsonl(ENG / 'sources/preference.jsonl.gz')
    preference = {i: r for i, r in enumerate(preference_list)}
    directed = {r['row']: r for r in read_jsonl(ENG / 'directed-pairs.jsonl')}
    assert len(preference) == 9125 and len(directed) == 5398
    train = [dict(row=i, chosen_length=len(preference[i][directed[i]['chosen']]), rejected_length=len(preference[i][directed[i]['rejected']])) for i in directed if directed[i]['split'] == 'train']
    validation = [dict(row=i, chosen_length=len(preference[i][directed[i]['chosen']]), rejected_length=len(preference[i][directed[i]['rejected']])) for i in directed if directed[i]['split'] == 'val']
    result = {
        'training_length_bias': {
            'train': summarize_lengths(train, 'chosen'),
            'validation': summarize_lengths(validation, 'chosen'),
        },
        'B0': error_analysis('B0', preference, directed),
        'B1': error_analysis('B1', preference, directed),
    }
    # Reproduce the locked public metrics before interpreting anything.
    assert math.isclose(result['B0']['overall']['accuracy'], 0.593103448275862, abs_tol=1e-12)
    assert math.isclose(result['B1']['overall']['accuracy'], 0.7310344827586207, abs_tol=1e-12)
    assert math.isclose(result['B0']['overall']['both_order_consistency'], 0.1206896551724138, abs_tol=1e-12)
    assert math.isclose(result['B1']['overall']['both_order_consistency'], 0.7758620689655172, abs_tol=1e-12)
    (OUT / 'error-analysis.json').write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + '\n')
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
