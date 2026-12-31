"""Optional cluster-side audit of paired-numeric.json. Never writes any raw records."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]


def project(run):
    """Verify input digests, then retain numeric sufficient statistics in task order."""
    summary = json.loads((ROOT / 'SUMMARY.json').read_bytes())
    protocol = json.loads((ROOT / 'protocol.json').read_bytes())

    def rows(group, name, pin):
        raw = (run / 'results' / group / (name + '.jsonl')).read_bytes()
        if hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError(f'Unexpected source digest for {group}/{name}')
        return [json.loads(line) for line in raw.splitlines()]

    out = {'version': 1, 'models': {}, 'margins': {}}
    for name in summary['models']:
        gen = rows('gen', name, summary['generation']['panels'][name]['sha256'])
        assert len(gen) == 1600
        keys = [r['key'] for r in gen if r['dataset'] == 'open']
        assert keys == [f'open-{i:04d}' for i in range(459)]
        iv = rows('ifeval', name, summary['ability']['per_model'][name]['IFEval']['sha256'])
        gm = rows('gsm8k', name, summary['ability']['per_model'][name]['GSM8K']['sha256'])
        for panel, data in [('IFEval', iv), ('GSM8K', gm)]:
            expected = [(r['key'], r['output_sha256']) for r in gen if r['dataset'] == panel]
            assert expected == [(r['key'], r['output']) for r in data]
        if name == 'M1':
            out['constraint_counts'] = [int(r['n']) for r in iv]
        assert [r['n'] for r in iv] == out['constraint_counts']
        assert all(r['ok'] == (r['n'] == r['passed']) for r in iv)
        assert all(r['parsed'] or not r['exact'] for r in gm)
        out['models'][name] = {
            'open_chars': [int(r['chars']) for r in gen if r['dataset'] == 'open'],
            'open_eos': [int(r['eos']) for r in gen if r['dataset'] == 'open'],
            'passed': [int(r['passed']) for r in iv],
            'math': [int(r['exact']) if r['parsed'] else -1 for r in gm],
        }

    # Drop question identifiers, texts, predictions, answer keys and raw model scores.
    for judge in summary['judges']:
        data = rows('judges', judge, summary['judge_readout']['judges'][judge]['sha256'])
        grouped = {(r['left'], r['right'], r['q']): r for r in data}
        assert len(grouped) == len(data) == 5508
        pairs = []
        for left, right in protocol['blind']['pairs']:
            ordered = [grouped.pop((left, right, k)) for k in keys]
            assert all(z['score_valid'] for z in ordered)
            assert all(z['identical'] == (z['d_ab'] is None and z['d_ba_oriented'] is None)
                       for z in ordered)
            pairs.append([[z['d_ab'], z['d_ba_oriented']] for z in ordered])
        assert not grouped
        out['margins'][judge] = pairs
    return out


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit('python3 -IB src/numeric_projection.py PATH_TO_ORIGINAL_RUN')
    expected = json.loads((ROOT / 'verification/paired-numeric.json').read_bytes())
    assert project(Path(sys.argv[1])) == expected
    print('Numeric projection matches all sealed inputs.')
