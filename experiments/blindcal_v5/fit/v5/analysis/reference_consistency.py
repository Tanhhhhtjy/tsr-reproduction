"""Endpoint-only descriptive tabulation. Compares strings, never produces or changes an evaluation score."""
from collections import Counter, defaultdict
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'src'))
import fit_common as cfg
from panel_episode import expected


def collect():
    cfg.clear_devices()
    d = cfg.RUN / 'evaluation'
    decision = cfg.read(d / 'decision.json')
    assert decision['complete'] and decision['independent']['official_vs_frozen'] == 'agree'
    for fn, h in decision['digests'].items():
        assert cfg.hashfile(d / fn) == h
    out = cfg.read(d / 'seals/outputs.json')
    work = cfg.check_frozen(d / 'work.json', cfg.read(d / 'registry.json')['sha'])
    judged = cfg.read(d / 'judgments.json')
    reads = cfg.read(d / 'panel-readings.json')
    assert cfg.idh(reads) == out['outputs'] and cfg.idh(work['pairs']) == out['edges']
    groups = defaultdict(Counter)
    both = defaultdict(list)
    unique = Counter()
    for k, row in judged.items():
        if row['kind'] != 'closed':
            continue
        qid = row['qid']
        note = work['notes'][qid]
        assert note['kind'] == row['route']
        r, s = [reads[expected(qid, k, slot)] for slot in range(2)]
        if note['kind'] != 'Reference':
            bucket = note['kind']
            assert r['claims'] is None and s['claims'] is None
        else:
            a, b = r['claims']
            assert s['claims'] == [b, a]
            ref = note['value']
            hits = [j for j, v in enumerate([a, b]) if v and v != 'NONE' and v == ref]
            if len(hits) == 2:
                bucket = 'both_match'
            elif len(hits) == 0:
                bucket = 'neither_matches'
            else:
                bucket = 'winner_only' if hits[0] == row['winner'] else 'loser_only'
                selected = row['delta']
                unique['views'] += 1
                unique['follows_exact_match'] += int(selected is not None and (1 - 2 * hits[0]) * selected > 0)
                unique['both_follow'] += int(row['f'] is not None and row['r'] is not None and
                                             (1 - 2 * hits[0]) * row['f'] > 0 and (2 * hits[0] - 1) * row['r'] > 0)
        both[row['source']].append((row['pass_view'], bucket))
        for name in (bucket, 'all_views'):
            groups[name].update(views=1, correct=int(row['pass_view']), flips=int(row['order_class'] == 'opposite'),
                                invalid=int(row['order_class'] == 'invalid'), ties=int(row['order_class'] == 'tie'))
    assert len(both) == 192 and all(len(y) == 2 for y in both.values())
    assert groups['all_views']['views'] == 384 and groups['all_views']['correct'] == decision['diagnostics']['closed_views_correct']
    cross = defaultdict(Counter)
    for items in both.values():
        n = sum(bucket == 'winner_only' for _, bucket in items)
        cross[str(n)].update(sources=1, double_correct=int(all(v for v, _ in items)))
    assert sum(a['double_correct'] for a in cross.values()) == cfg.read(d / 'panels.json')['closed'][0]
    return dict(description='Exact Q to C equality, with the signed winner as the side label. Does not verify either string independently. No normalization or rescoring.',
                digest=cfg.hashfile(d / 'decision.json'), by_view=dict(groups), exactly_one=unique,
                by_count_of_winner_only_views=dict(cross))


if __name__ == '__main__':
    tab = collect()
    cfg.write(HERE / 'reference_consistency.json', tab)
    print(cfg.compact(tab))
