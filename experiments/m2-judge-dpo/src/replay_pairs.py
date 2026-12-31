"""Rebuild slot IDs from the public B42 release, without exporting candidate texts."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
import tarfile
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pairs import choose
from project_meta import project
from pins import js, th

ROOT = Path(__file__).resolve().parents[1]
HASHES = {
    'b42-blind': 'd78de670d7c3bdc1d2d806fee5b2b166609c7a4f18f96c18dd6d3622a7f6dedb',
    'b42-labels': 'e136344cfdd734ad99e697aebf38ab3374bcbe58c7430386140bc4f78deaea21',
}
PROTOCOL = json.loads((ROOT / 'protocol.json').read_bytes())
PINS = PROTOCOL['sources']['b42']


def rows(data, sha256):
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError('Source checksum mismatch')
    return [json.loads(line) for line in data.splitlines() if line]


def member(directory, archive, name, digest):
    path = directory / (archive + '.tar.gz')
    if hashlib.sha256(path.read_bytes()).hexdigest() != HASHES[archive]:
        raise ValueError('Release checksum mismatch')
    with tarfile.open(path, 'r:gz') as stream:
        item = stream.getmember(archive + '/' + name)
        assert item.isfile()
        with stream.extractfile(item) as f:
            return rows(f.read(), digest)


def routing(directory):
    # project() takes only UID, pool ID, arm, self-scores and original selected slots.
    data = member(directory, 'b42-labels', 'labels.jsonl',
                  '681b2e8045c69c1fb33f018e0c8b67b68c181c62d498770fae40bfb9242e6c95')
    projected = [v for z in data if (v := project(z)) is not None]
    assert len(projected) == 1536
    assert th(''.join(js(x)+'\n' for x in projected)) == PINS['routing.jsonl']
    return projected


def selections(path):
    data = rows(gzip.decompress(path.read_bytes()), PINS['selections_v4r_blind.jsonl'])
    picks = {z['pool_id']:z for z in data}
    assert len(picks) == len(data) == 3072
    return picks


def replay(directory, selector):
    projected = routing(directory)
    picks = selections(selector)
    questions = member(directory, 'b42-blind', 'questions.jsonl', PINS['questions.jsonl'])
    pools = member(directory, 'b42-blind', 'pools.jsonl', PINS['pools.jsonl'])
    qs = {q['uid']:q['question'] for q in questions}
    bank = {x['pool_id']:x for x in pools}
    assert len(qs) == len(questions) == 768 and set(bank) == set(picks)
    index = {}
    for row in projected:
        uid, pid = row['uid'], row['pool_id']
        pool, pick = bank[pid], picks[pid]
        assert uid == pick['uid'] == pool['uid'] and qs[uid] == pool['question']
        assert [r['slot'] for r in pool['candidates']] == list(range(7))
        index[uid, row['arm']] = dict(pid=pid, texts=[r['text'] for r in pool['candidates']],
            scores=row['scores'], original=row['selected'], hi=pick['chosen_slot'],
            lo=pick['rejected_slot'], gap=pick['direct_delta'])
    assert len(index) == 1536
    for arm in range(1, 5):
        selected, drops = [], Counter()
        for uid, text in qs.items():
            m, b = index[uid, 'M1'], index[uid, 'B']
            out = choose(arm, m, b)
            if isinstance(out, str):
                drops[out] += 1
                continue
            i, j = out
            p = m if arm == 2 else b
            x, y = p['texts'][i], m['texts'][j]
            scores = [p['scores'][i], m['scores'][j]] if arm == 1 else [p['gap'], m['gap']]
            selected.append(dict(uid=uid, left=[p['pid'], i], right=[m['pid'], j],
                                 chars=[len(x), len(y)], hashes=list(map(th, (text, x, y))), selector=scores))
        target = ROOT / 'inputs' / f'slots-{arm}.jsonl'
        assert ''.join(js(z)+'\n' for z in selected).encode() == target.read_bytes()
        assert drops == PROTOCOL['arms']['counts_steps'][str(arm)]['drop_first']
        print(f'A{arm}: {len(selected)} pairs match byte-for-byte')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit('python3 -IB src/replay_pairs.py DIR_WITH_ARCHIVES [SELECTION_GZ]')
    default = ROOT.parent / 'future-b42-joint' / 'selections_v4r_blind.jsonl.gz'
    replay(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) == 3 else default)
