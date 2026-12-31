"""Check original run pins, four projections, eight schedules and the published tables."""
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inputs import schedule

ROOT = Path(__file__).resolve().parents[1]


def digest(name):
    return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()


def read(name):
    return json.loads((ROOT / name).read_bytes())


def integrity():
    files = {}
    for row in (ROOT / 'SHA256SUMS').read_text().splitlines():
        pin, name = row.split('  ', 1)
        path = ROOT / name
        assert path.resolve().is_relative_to(ROOT) and not path.is_symlink()
        assert name not in files and digest(name) == pin, name
        files[name] = pin
    lock, summary = read('freeze.json'), read('SUMMARY.json')
    assert digest('freeze.json') == summary['freeze'] == 'f201efa7903ff912256613a3c578384b228bdd0b505c10171ad0c30c602e6cbb'
    assert digest('protocol.json') == lock['protocol_sha256'] == summary['protocol']
    assert digest('SUMMARY.json') == 'df21631af9094b48cd7e9e7f72d456fcf127b74d9477e0cc37b613f2b21cd159'
    for name in files.keys() & lock['files'].keys():
        assert files[name] == lock['files'][name], name
    for k, v in [('open','open-stats'), ('ability','benchmark-stats'), ('trainer','training'),
                 ('resource','resources'), ('judge_readout','judge'), ('generation','decoded')]:
        assert summary[k] == read(f'verification/{v}.json')
    assert read('verification/diagnostics.json')['summary_sha256'] == files['SUMMARY.json']
    assert read('verification/benchmarks-second.json')['verified_differences'] == 54
    assert read('verification/handoff.json')['all_closed']
    assert all(v['n']==v['valid']==10958 for v in summary['judge_readout']['judges'].values())
    assert summary['generation']['n'] == 14400
    return summary


def check_training(summary):
    policy = read('protocol.json')
    arms = []
    steps = 0
    for i, n in enumerate([178, 338, 357, 692], 1):
        rows = [json.loads(s) for s in (ROOT / f'inputs/slots-{i}.jsonl').read_bytes().splitlines()]
        assert len(rows) == len({r['uid'] for r in rows}) == n
        for r in rows:
            assert set(r) == {'uid','left','right','chars','hashes','selector'}
            assert re.fullmatch('qa[34]_[0-9]+', r['uid'])
            assert len(r['hashes']) == 3 and all(re.fullmatch('[0-9a-f]{64}', z) for z in r['hashes'])
            assert r['hashes'][1] != r['hashes'][2]
            for pid, slot in (r['left'], r['right']):
                assert re.fullmatch('[0-9a-f]{24}', pid) and slot in range(7)
            assert (r['left'][0] == r['right'][0]) == (i == 2)
            pos, neg = r['chars']
            assert 0 < pos <= 2500 and neg > 0
            a, b = r['selector']
            if i == 1:
                assert 1 <= b < a <= 5
            else:
                assert min(a, b) >= 0.30 and neg <= 2500
            if i in (2, 3):
                assert abs(pos-neg) <= 300
        spec = policy['arms']['counts_steps'][str(i)]
        assert sum(spec['drop_first'].values()) + n == 768
        assert spec['n'] == n and spec['steps'] == math.ceil(n / 8)
        assert spec['length_change'] == statistics.mean(r['chars'][0]-r['chars'][1] for r in rows)
        arm_plan = read(f'inputs/schedule-{i}.json')
        assert set(arm_plan) == {'42', '43'}
        for seed in (42, 43):
            plan = arm_plan[str(seed)]
            assert plan == schedule(n, seed)
            assert sorted(j for block in plan for micro in block for j in micro) == list(range(n))
            name = f'A{i}s{seed}'
            info = summary['trainer']['models'][name]
            assert info['n'] == n and info['steps'] == len(plan) == spec['steps']
            assert info['visits_each'] == 1 and abs(info['first']-math.log(2)) < 1e-4
            assert summary['generation']['panels'][name]['weight_sha256'] == info['weight_hash']
            steps += len(plan)
        arms.append(rows)
    assert arms[2] == [r for r in arms[3] if abs(r['chars'][0]-r['chars'][1]) <= 300]
    uid = [{r['uid'] for r in rows} for rows in arms]
    assert [[len(a & b) for b in uid] for a in uid] == summary['overlap']
    assert steps == 396 and all(not any(b['cross'].values()) for b in summary['coverage']['evaluation']['overlap'].values())


def check_report(doc):
    table = [r.split('|')[1:-1] for r in (ROOT / 'REPORT.md').read_text().splitlines() if r.startswith('|')]
    header = [r for r in table if r[0].startswith('A') and ' 对 ' in r[0]]
    assert len(header) == 6
    for name, *data in header:
        key = name.replace(' 对 ', '-vs-').replace('M1', 'A0')
        target = []
        for judge in doc['judges']:
            row = doc['open']['judges'][judge][key]['mean']['scores']
            a, b = row['raw_win']['point'], row['cap_win']['point']
            lo, hi = row['cap_win']['ci95']
            target.extend([f'{100*a:.2f}%', f'{100*b:.2f}% [{100*lo:.2f}, {100*hi:.2f}]'])
        assert data == target, name
    for arm, info in doc['by_arm'].items():
        key = 'M1' if arm == '0' else 'A'+arm
        volume, ability = [r[1:] for r in table if r[0] == key]
        d = info['mean_volume']['open']
        assert volume == [f'{d[k]:,.1f}' for k in ('mean','median','p90')] + [f'{100*d[k]:.2f}%' for k in ('over','cap')]
        b = info['mean_benchmarks']
        coverage = statistics.fmean(doc['ability']['per_model'][m]['GSM8K']['coverage'] for m in info['models'])
        assert ability == [f'{100*v:.2f}%' for v in (b['strict'], b['strict_instruction'], b['exact'], coverage, b['upper_including_unknown'])]


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python -O disables the checks')
    summary = integrity()
    check_training(summary)
    check_report(summary)
    print('OK: manifest, frozen pins, 1,565 ordered slot pairs, 8 schedules, 396 steps and 16 report rows.')
