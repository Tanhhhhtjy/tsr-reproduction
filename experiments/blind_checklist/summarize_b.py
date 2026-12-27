"""Reconstruct the Q/B-only continuation from fixed, approved development records.

This is CPU-only. It never looks for full Route A or substitutes missing A scores.
Prints only aggregate statistics. Input is the controlled original experiment root.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from layout import END, PROMPTS, htext, Interface, load_tokenizer
from replay import digest, require
from route_b import PANELS, endpoints, oriented, transitions

EXPECTED = dict(closed=384, public=272, pool=315, diverse=193, anchor=4)
SETS = ('micro-Q', 'micro-AB', 'full-Q', 'full-B')


def load(path, pin=None):
    if pin is not None:
        require(digest(path) == pin, 'file digest ' + path.name)
    return json.loads(path.read_bytes())


def select_tapes(stage, rows):
    """Drop the eliminated arm in the micro receipt, never in a new batch."""
    keys = Counter(k.split('-', 1)[0] for k in rows)
    require(keys == {
        'micro-Q': {'Q': 28}, 'micro-AB': {'A': 56, 'B': 56},
        'full-Q': {'Q': 647}, 'full-B': {'B': 2280}
    }[stage], 'unexpected stage contents')
    return {k: row for k, row in rows.items() if not k.startswith('A-')}


def check_keys(book, edges):
    require(Counter(v['panel'] for v in edges.values()) == EXPECTED, 'panels')
    question_ids = {v['qid'] for v in edges.values()}
    require(len(question_ids) == 675, 'question identity')
    tickets = {'Q-' + q for q in question_ids}
    tickets.update('B-' + k + '-' + side for k in edges for side in ('AB', 'BA'))
    require(book.keys() == tickets, 'not a complete, two-order Q/B study')
    for k, rec in book.items():
        require(rec['stop'] in ('EOS', 'CAP'), 'invalid stopping reason')
        if k.startswith('Q-'):
            require(rec['scores'] is None, 'unexpected score on a checklist')
        elif rec['scores'] is not None:
            scores = rec['scores']
            require(len(scores) == 2, 'expected both scores')
            for score in scores:
                require(all(0 <= score[f] <= 5 for f in ('u3', 'u1', 'digit')),
                        'nonfinite/out of range')
                require(score['digit'] in range(6), 'invalid raw digit')


def validate_inputs(root, binding):
    primary = load(root / 'protocol.json', binding['original'])
    continuation = load(root / 'route-b' / 'protocol.json', binding['continuation'])
    require(primary['messages'] == PROMPTS, 'different prompts')
    require(continuation['reuse']['old_protocol'] == binding['original'], 'parent protocol')
    require(continuation['reuse']['stage1'] == {k: binding['seals'][k] for k in SETS[:2]},
            'preflight reuse mismatch')

    def private(kind):
        name = 'private/' + kind + '.json'
        return load(root / name, primary['frozen_inputs'][name])

    edges, candidates, labels, votes = map(private, ('edges', 'candidate', 'labels', 'votes'))
    qs = private('questions')
    require(set(qs) == {e['qid'] for e in edges.values()}, 'unique question join')
    require(all(htext(v) == k for k, v in qs.items()), 'changed question')
    for e in edges.values():
        require(len(e['cids']) == len(e['slots']) == 2 and e['cids'][0] != e['cids'][1],
                'invalid edge')
        for cid, slot in zip(e['cids'], e['slots']):
            c = candidates[cid]
            require(all(e[x] == c[x] for x in ('panel', 'qid', 'group')), 'wrong group')
            require(c['slot'] == slot and htext(c['text']) == c['digest'], 'candidate binding')
    return edges, candidates, labels, votes


def read_tapes(root, binding):
    book, ids = {}, {}
    for stage in SETS:
        later = stage.startswith('full')
        folder = root / ('route-b' if later else 'run') / 'seals'
        seal = load(folder / (stage + '.json'), binding['seals'][stage])
        require(seal['stage'] == stage and seal['protocol'] == binding['original'],
                'wrong first protocol')
        if later:
            require(seal['stage2'] == binding['continuation'], 'wrong second protocol')
        require(seal['complete_logits_verified'] and seal['coordinates_equal'], 'reader failure')
        fresh = load(folder / (stage + '-readings.json'), seal['readings_sha'])
        part = select_tapes(stage, fresh)
        require(book.keys().isdisjoint(part), 'duplicate direction')
        book.update(part)
        if stage.endswith('Q'):
            checklists = load(folder / (stage + '-ids.json'), seal['ids_sha'])
            require({'Q-' + q for q in checklists} == part.keys(), 'checklist ids')
            require(ids.keys().isdisjoint(checklists), 'duplicate checklist')
            ids.update(checklists)
    combined = load(root / 'route-b' / 'seals' / '675-ids.json', binding['checklist_bank'])
    require(ids == combined, 'wrong checklist bank')
    for q, tokens in combined.items():
        row = book['Q-' + q]
        require(row['n'] == len(tokens) and bool(tokens), 'Q length')
        require((tokens[-1] in END) == (row['stop'] == 'EOS'), 'Q stop')
    return book


def format_counts(panel, edges, book):
    rows = [book['B-' + k + '-' + side] for k, e in edges.items()
            if e['panel'] == panel for side in ('AB', 'BA')]
    masses = [s['Z'] for row in rows for s in (row['scores'] or ())]
    n = len(rows)
    return dict(n=n, valid=len(masses) // 2, cap=sum(r['stop'] == 'CAP' for r in rows),
                mean_tokens=sum(r['n'] for r in rows) / n,
                Z_min=min(masses, default=None),
                Z_mean=math.fsum(masses) / len(masses) if masses else None)


def reproduce(root, binding, field):
    inputs = validate_inputs(root, binding)
    edges = inputs[0]
    book = read_tapes(root, binding)
    check_keys(book, edges)
    rows = oriented(book, edges, field)
    actual, target, _ = endpoints(rows, *inputs)
    for panel in PANELS:
        actual[panel]['format'] = format_counts(panel, edges, book)
    tab = root / 'route-b' / 'tables'
    seal = load(tab / 'seal.json', binding['tables'])
    saved = load(tab / 'panels.json', seal['bindings']['panels.json'])
    require(actual == saved['BlindCheck-' + field], 'primary table differs')
    controls, changes = {}, {}
    gaps = load(root / 'route-b' / 'checks' / 'baseline-gaps.json', binding['baseline_gaps'])
    for name, ref in gaps.items():
        controls[name], flags, _ = endpoints(ref, *inputs, paired=name in ('PairCal', 'pairwise'))
        require(controls[name] == saved[name], 'reference table differs')
        if field == 'u3':
            changes[name] = transitions(flags, target, edges)
    if field == 'u3':
        table = load(tab / 'transitions.json', seal['bindings']['transitions.json'])
        require(changes == table, 'paired difference differs')
    return dict(field=field, counts={'Q': 675, 'B': 2336}, validated=True,
                comparison=changes, controls=controls, results=actual)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    cli.add_argument('--field', choices=('u3', 'u1', 'digit'), default='u3')
    cli.add_argument('--tokenizer', type=Path, help='Optionally check every physical input')
    arg = cli.parse_args()
    spec = load(Path(__file__).with_name('manifest-stage2.json'))
    results = reproduce(arg.root, spec, arg.field)
    if arg.tokenizer:
        import os
        from continuation import verify_layouts

        os.environ['HF_HUB_OFFLINE'] = '1'
        os.environ['CUDA_VISIBLE_DEVICES'] = ''
        original = load(arg.root / 'protocol.json', spec['original'])
        for name in ('tokenizer.json', 'tokenizer_config.json'):
            require(digest(arg.tokenizer / name) == original['assets']['files'][name][0],
                    'tokenizer digest')
        interface = Interface(load_tokenizer(arg.tokenizer))
        results['layouts'] = verify_layouts(arg.root, interface, original)
    print(json.dumps(results, sort_keys=True, allow_nan=False))
