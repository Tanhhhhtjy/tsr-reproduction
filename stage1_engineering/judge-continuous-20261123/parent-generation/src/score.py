"""Original last-number scorer on all aligned receipts. No semantic grading."""
import json
import random
import statistics
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import B, OLD, OUT, SOUP, SRC, arm_dir, inputs, load, pin, put, sha
from retention_scores import REFUSAL, score_assistant, tests
from validation import boot_paired
import pyarrow.parquet as pq


def contrast(grades, left, right):
    a, b = grades[left], grades[right]
    assert [r['i'] for r in a] == [r['i'] for r in b]
    score = boot_paired([int(r['ok']) for r in a], [int(r['ok']) for r in b])
    diff = [int(y['ok'])-int(x['ok']) for x, y in zip(a, b)]
    rng = random.Random(20261123)
    draw = sorted(sum(diff[i] for i in rng.choices(range(200), k=200))/200 for _ in range(1000))
    assert score == dict(point=sum(diff)/200, lo=draw[24], hi=draw[974])
    return dict(**score, wrong_to_correct=diff.count(1), correct_to_wrong=diff.count(-1),
                both_correct=sum(x['ok'] and y['ok'] for x, y in zip(a,b)),
                both_wrong=sum(not x['ok'] and not y['ok'] for x, y in zip(a,b)))


def main():
    spec = inputs()
    ledger = load(OUT/'generation-ledger.json')
    verification = load(OUT/'token-verification.json')
    assert ledger['cumulative'] <= ledger['limit'] == 40 and ledger['api_usd'] == ledger['new_fits'] == 0
    assert verification['verified'] and verification['verified_receipts'] == 800
    assert tests() == load(OLD/'validator-lock.json')
    plan = load(B/'evaluation-plan.json')['generation_retention']
    source = plan['source_pins']['GSM8K']
    rows = pq.read_table(source['path'], columns=['question','answer']).to_pylist()
    historical = load(SOUP/'runs/PL/retention.json')
    grades, profiles = {}, {}
    for arm in ('B0', 'PL', 'P', 'L'):
        root = SOUP if arm in ('B0','PL') else OUT
        entries = []
        elapsed = 0
        for i in plan['indices']['GSM8K']:
            p = root/'retention'/arm/'GSM8K'/f'{i}.json'
            pin(p, verification['hashes'][arm][str(i)])
            r = load(p)
            entry = dict(i=i, **score_assistant('GSM8K', rows[i], r['text']),
                         empty=not r['text'].strip(), refusal=bool(REFUSAL.search(r['text'])),
                         chars=len(r['text']), tokens=r['new_tokens'], eos=r['eos'],
                         cap=r['cap_hit'], sha256=sha(p))
            entries.append(entry)
            elapsed += r['seconds']
        assert len(entries) == 200
        if root == SOUP:
            assert historical['raw']['GSM8K']['grades'][arm] == entries
        grades[arm] = entries
        totals = {k:sum(v[k] for v in entries) for k in ('ok','eos','cap','empty','refusal','tokens')}
        profiles[arm] = dict(n=len(entries), correct=totals['ok'], accuracy=totals['ok']/len(entries),
            eos=totals['eos'], cap=totals['cap'], empty=totals['empty'], refusal=totals['refusal'],
            generated_tokens=totals['tokens'], mean_tokens=statistics.mean(r['tokens'] for r in entries),
            mean_chars=statistics.mean(r['chars'] for r in entries), generation_seconds_sum=elapsed)
    paired = {f'{b}_minus_{a}':contrast(grades,a,b) for a,b in
              [('B0','PL'),('B0','P'),('B0','L'),('PL','P'),('PL','L'),('L','P')]}
    assert all(historical['records']['GSM8K'][s] == paired['PL_minus_B0'][s] for s in ['point','lo','hi'])
    evidence = [OUT/'input-lock.json', OUT/'token-verification.json', OUT/'generation-ledger.json',
                OLD/'validator-lock.json', OLD/'src/retention_scores.py', B/'src/validation.py',
                *sorted(SRC.glob('*.py'))]
    for arm in ('P','L'):
        evidence.extend(arm_dir(arm)/p for p in ('loaded.json','generation-complete.json'))
    result = dict(dataset='Frozen GSM8K, ordinary chat', indices=plan['indices']['GSM8K'],
        input_hashes=spec['source_hashes'], evidence_hashes={str(p):sha(p) for p in evidence},
        parents=spec['parents'], decode=spec['decode'], arms=profiles, grades=grades, paired_raw=paired,
        bootstrap=dict(unit='aligned question',resamples=1000,seed=20261123,sorted_zero_based_endpoints=[24,974]),
        raw_metric='Frozen scorer: last marked #### number if present, otherwise last number. Trailing quantities can differ from the intended final answer.',
        prior_PL_disposition=load(SOUP/'status.json')['outcome'], semantic_blind_review='pending',
        new_generations=400, new_fits=0, cumulative_fits=spec['imported_fits'], new_TSR_candidates=0,
        external_api_calls=0, api_usd=0, gpu_hours={k:ledger[k] for k in ('previous','group_hours','cumulative','limit')},
        leases=ledger['leases'])
    dest = OUT/'generation-summary.json'
    if dest.exists():
        assert result == load(dest)
    else:
        put(dest, result)
    dest.chmod(0o400)
    seal = OUT/'generation-summary.sha256'
    signature=sha(dest)+'  generation-summary.json\n'
    if seal.exists():
        assert seal.read_text()==signature
    else:
        with seal.open('x') as stream:
            stream.write(signature)
        seal.chmod(0o400)
    print(json.dumps(dict(correct={a:v['correct'] for a,v in profiles.items()},sha256=sha(dest))))


if __name__ == '__main__':
    main()
