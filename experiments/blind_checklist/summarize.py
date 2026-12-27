"""Compute the development endpoint tables from a released BlindCheck evaluation.

Only stage 0 identity files and signed, post-inference measurements are needed.
No model or GPU. Never produce a four-panel result from a preflight subset.
"""
import argparse
import json
import sys
from pathlib import Path
from collections import Counter, defaultdict
from itertools import combinations

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyse import byorder, evaluate, vote_stats
from layout import gate
from native import correct, group_stats, pool_group
from replay import digest, require


def join(e, book, field):
    def get(key):
        x = book[key]['scores']
        return [m[field] for m in x] if x is not None else None

    a, b = [get('A-' + item) for item in e['cids']]
    return evaluate(get('B-' + e['id'] + '-AB'), get('B-' + e['id'] + '-BA'),
                    a[0] if a else None, b[0] if b else None)


def compare_micro(meta, cert, graph, book):
    checklist = valid_a = valid_b = anchors_a = anchors_b = 0
    for k in meta['main']:
        r = graph[k]
        q = book['Q-' + r['qid']]
        checklist += int(q['nonempty'] and q['stop'] == 'EOS' and q['n'] < 192)
        valid_a += sum(bool(book['A-' + i]['scores']) for i in r['cids'])
        valid_b += sum(bool(book['B-' + k + '-' + o]['scores']) for o in ('AB', 'BA'))
    for k in meta['anchors']:
        z = join(dict(graph[k], id=k), book, 'u3')
        anchors_a += correct(z['A'], cert[k])
        anchors_b += correct(z['B'], cert[k])
    totals = [checklist, valid_a, valid_b, anchors_a, anchors_b]
    return dict(totals=totals, checks=gate(*totals), passed=all(gate(*totals).values()))


def summarize(graph, book, labels, votes, slots, field):
    result = {}
    for panel, n in [('closed',384), ('anchor',4), ('pool',315), ('diverse',193), ('public',272)]:
        edges = {k: v for k, v in graph.items() if v['panel'] == panel}
        require(len(edges) == n, 'panel size')
        rows = {k: join(dict(e, id=k), book, field) for k, e in edges.items()}
        counts = {'order': byorder(list(rows.values()))}
        for arm in ['A','B','mean']:
            if panel in ['public','anchor','closed']:
                flags = {k: correct(r[arm], labels[k]['winner']) for k, r in rows.items()}
                out = {'correct': sum(flags.values())}
                if panel == 'closed':
                    paired = Counter(labels[k]['source'] for k, ok in flags.items() if ok)
                    out['both'] = sum(n == 2 for n in paired.values())
                if panel == 'public':
                    out.update({z: sum(labels[k][z] and v for k, v in flags.items())
                                for z in ('short', 'near', 'long')})
            else:
                sets = ['pool', 'supplement'] if panel == 'pool' else ['diverse']
                out = {category: vote_stats([(v[arm], votes[k]['votes']) for k, v in rows.items()
                                             if k in votes and votes[k]['set'] == category])
                       for category in sets}
            counts[arm] = out
        if panel == 'pool':
            scores, gaps = defaultdict(dict), defaultdict(dict)
            for k, row in rows.items():
                edge = edges[k]
                group = edge['group']
                gaps[group][tuple(edge['slots'])] = row['B']
                for i, cid in zip(edge['slots'], edge['cids']):
                    s = book['A-' + cid]['scores']
                    scores[group][i] = s[0][field] if s else None
            require(set(gaps) == set(slots) and len(slots) == 15, 'slot coverage')
            a_counts = b_counts = feasible = 0
            for group, members in slots.items():
                require(set(gaps[group]) == set(combinations(range(7),2)), 'group coverage')
                singles = [scores[group][i] for i in range(7)]
                feasible += any(t['nonblank'] and t['chars'] <= 2500 for t in members)
                a_counts += pool_group(members, singles)['wide']
                b_counts += group_stats(gaps[group], members)['both_wide']
            counts['groups'] = dict(A_wide=a_counts, B_both_wide=b_counts, feasible=feasible)
        result[panel] = counts
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path, help='Private run root; data are never shipped here')
    ap.add_argument('--field', choices=['u1','u3','digit'], default='u3')
    args = ap.parse_args()

    def read(p):
        return json.loads((args.root/p).read_bytes())

    pin = read('freeze.json')['protocol']
    require(pin == digest(args.root/'protocol.json'), 'protocol')
    spec = read('protocol.json')

    def bound(k):
        name = 'private/' + k + '.json'
        require(digest(args.root/name) == spec['frozen_inputs'][name], 'input')
        return read(name)

    book = {}

    def add(stage):
        ref = read('run/seals/'+stage+'.json')
        file = 'run/seals/'+stage+'-readings.json'
        require(ref['protocol'] == pin and ref['readings_sha'] == digest(args.root/file), 'seal')
        records = read(file)
        require(not (records.keys() & book.keys()), 'overlap')
        book.update(records)

    graph = bound('edges')
    for phase in ('micro-Q', 'micro-AB'):
        add(phase)
    require(len(book) == 140, 'incomplete preflight')
    result = compare_micro(bound('micro'), bound('anchor-cert'), graph, book)
    if result['passed']:
        for phase in ('full-Q', 'full-A', 'full-B'):
            add(phase)
        require(len(book) == 4568, 'incomplete four-panel package')
        slots = defaultdict(lambda: [None]*7)
        for c in bound('candidate').values():
            if c['panel'] == 'pool':
                from layout import htext
                t = c['text']
                slots[c['group']][c['slot']] = dict(
                    chars=len(t), nonblank=bool(t.strip()), strip_sha=htext(t.strip()))
        result['panels'] = summarize(
            graph, book, bound('labels'), bound('votes'), slots, args.field)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
