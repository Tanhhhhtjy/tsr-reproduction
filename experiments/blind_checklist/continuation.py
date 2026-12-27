"""Offline Q/B-only continuation of previously sealed micro batches.

These functions consume already authorized data and never open a device. Render
Q in a question-only process. Publish B inputs only after all Q rows seal.
"""
import hashlib
import json

from layout import END, LIMITS, htext, signature
from replay import digest, require


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(',', ':')).encode('utf-8')


def hash_object(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def clean(ids):
    require(0 < len(ids) <= LIMITS['Q'], 'invalid checklist length')
    inner = ids[:-1] if ids[-1] in END else ids
    require(all(0 <= token < 151643 for token in inner), 'control token in checklist')
    return inner


def pack(ids, mask, prior=None):
    return dict(ids=ids, mask=mask, sha=signature(ids, mask),
                checklist_sha=None if prior is None else hash_object(prior))


def question_jobs(interface, questions):
    """No answer, ballot, metadata or reference column in the input contract."""
    for qid, question in questions.items():
        require(isinstance(question, str) and qid == htext(question), 'not the literal question')
        ids, mask, _ = interface.question(question)
        require(all(mask), 'unexpected hole in single question')
        yield 'Q-' + qid, pack(ids, mask)


def review_jobs(interface, questions, checklists, edges, candidates):
    """Both orders share the exact same IDs. A and B refer to slots, not routes."""
    require(set(questions) == set(checklists) == {v['qid'] for v in edges.values()},
            'incomplete checklist coverage')
    for key, e in edges.items():
        qid = e['qid']
        question = questions[qid]
        require(htext(question) == qid, 'question digest')
        ids = checklists[qid]
        prior = clean(ids)
        answers = [candidates[i] for i in e['cids']]
        require(len(answers) == 2 and len(set(e['cids'])) == 2, 'pair membership')
        for a, slot in zip(answers, e['slots'], strict=True):
            require(a['qid'] == qid and a['slot'] == slot and a['group'] == e['group']
                    and a['panel'] == e['panel'] and a['digest'] == htext(a['text']),
                    'candidate mismatch')
        left, right = [a['text'] for a in answers]
        for order, x, y in [('AB', left, right), ('BA', right, left)]:
            tokens, mask, spans = interface.review(
                question, prior, x, y, anchor=e['panel'] == 'anchor')
            pos, size, width = spans[0]
            require(width == LIMITS['Q'] and size == len(prior), 'checklist size')
            require(tokens[pos:pos + size] == prior, 'candidate-specific checklist')
            require(mask[pos:pos + width] == [1] * size + [0] * (width - size), 'checklist mask')
            yield f'B-{key}-{order}', pack(tokens, mask, ids)


def batches(jobs, reused, route):
    """Preserve precommitted, length-sorted microbatch geometry on the unseen tail."""
    require(route in ('Q', 'B'), 'unauthorized route')
    require(set(reused) <= jobs.keys(), 'unknown claimed reuse')
    require(all(k.startswith(route + '-') for k in jobs), 'mixed route')
    part = []
    for k in sorted(jobs.keys() - set(reused), key=lambda k: (len(jobs[k]['ids']), k)):
        size = len(jobs[k]['ids']) + LIMITS[route]
        require(size <= 4096, 'context overflow')
        if part and ((len(part) + 1) * size > 13568 or len(part) == 8):
            yield part
            part = []
        part.append(k)
    if part:
        yield part


def verify_layouts(root, interface, original):
    """Rebuild every Q/B tape including the 28 and 56 reused records, excluding A."""
    def read(f):
        return json.loads(f.read_bytes())

    def check(route, jobs, old_stage, new_stage):
        old = root / 'run' / 'inputs' / old_stage
        micro = read(old / 'manifest.json')['batches']
        pre = {k for b in micro.values() for k in b['keys'] if k.startswith(route + '-')}
        require(len(pre) == {'Q': 28, 'B': 56}[route], 'wrong number reused')
        groups = list(batches(jobs, pre, route))
        require([hash_object(g) for g in groups] == original['batch_ids'][new_stage],
                'reordered new batches')
        new = root / 'route-b' / 'inputs' / new_stage
        seen = set()
        for folder in (old, new):
            for gid, ref in read(folder / 'manifest.json')['batches'].items():
                if not ref['keys'][0].startswith(route + '-'):
                    require(folder == old and old_stage == 'micro-AB'
                            and all(k.startswith('A-') for k in ref['keys']), 'unexpected stage')
                    continue
                path = folder / (gid + '.json')
                require(digest(path) == ref['sha'], 'stored input digest')
                obj = read(path)
                keys = [k for k, _ in obj['items']]
                require(keys == ref['keys'] and hash_object(keys) == gid, 'batch membership')
                require(obj['route'] == route and obj['cap'] == LIMITS[route], 'cap or route')
                for k, job in obj['items']:
                    require(job == jobs[k] and k not in seen, 'changed render or duplicated row')
                    seen.add(k)
        require(seen == jobs.keys(), 'direction missing')
        return dict(total=len(seen), reused=len(pre), newly_generated=len(seen - pre))

    private = root / 'private'
    questions = read(private / 'questions.json')
    q = check('Q', dict(question_jobs(interface, questions)), 'micro-Q', 'full-Q')
    bank = read(root / 'route-b' / 'seals' / '675-ids.json')
    b = check('B', dict(review_jobs(interface, questions, bank, read(private / 'edges.json'),
                                    read(private / 'candidate.json'))), 'micro-AB', 'full-B')
    return dict(question=q, paired=b)
