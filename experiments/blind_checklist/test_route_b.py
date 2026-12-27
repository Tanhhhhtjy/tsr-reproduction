"""CPU-only regression tests for continuation and aggregate units."""
from itertools import combinations
from pathlib import Path
import os
import sys
import unittest

os.environ['CUDA_VISIBLE_DEVICES'] = ''
os.environ['HF_HUB_OFFLINE'] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parent))
import continuation as batch
import route_b as analysis
from analyse import vote_stats
from layout import htext, pair
from summarize_b import select_tapes


def examples():
    qid = htext('Question')
    questions = {qid: 'Question'}
    edges = {'p': dict(panel='anchor', group='g', qid=qid, slots=[0, 1], cids=['L', 'R'])}
    cand = {c: dict(panel='anchor', group='g', slot=i, qid=qid, text=c, digest=htext(c))
            for i, c in enumerate('LR')}
    return questions, {qid: [17, 18, 151645]}, edges, cand


class Renderer:
    """No tokenizer, network or model needed."""
    def question(self, text):
        z = list(text.encode())
        return z, [1] * len(z), []

    def review(self, q, check, x, y, anchor):
        n = len(check)
        return ([*check, *([151643] * (192 - n)), ord(x), ord(y)],
                [1] * n + [0] * (192 - n) + [1, 1], [[0, n, 192]])


class Reuse(unittest.TestCase):
    def test_only_question_read(self):
        q, _, _, _ = examples()
        items = dict(batch.question_jobs(Renderer(), q))
        self.assertEqual(next(iter(items.values()))['ids'], list(b'Question'))
        with self.assertRaises(ValueError):
            dict(batch.question_jobs(Renderer(), {next(iter(q)): 'Question with extra bytes'}))

    def test_shared_prefix(self):
        q, z, edge, c = examples()
        jobs = dict(batch.review_jobs(Renderer(), q, z, edge, c))
        ab, ba = jobs['B-p-AB'], jobs['B-p-BA']
        self.assertEqual(ab['checklist_sha'], ba['checklist_sha'])
        self.assertEqual(ab['ids'][:-2], ba['ids'][:-2])
        self.assertEqual(ab['ids'][-2:], ba['ids'][-2:][::-1])
        self.assertEqual(ab['mask'], ba['mask'])
        self.assertEqual(sum(ab['mask']), 4)

    def test_prior_coverage_and_candidate(self):
        q, z, edge, c = examples()
        with self.assertRaises(ValueError):
            dict(batch.review_jobs(Renderer(), q, {}, edge, c))
        c['L']['text'] = 'R'
        with self.assertRaises(ValueError):
            dict(batch.review_jobs(Renderer(), q, z, edge, c))

    def test_native_stop(self):
        self.assertEqual(batch.clean([42, 151645]), [42])
        self.assertEqual(batch.clean([42, 151643]), [42])
        self.assertEqual(batch.clean([42] * 192), [42] * 192)
        for bad in ([], [151645, 42], [42] * 193, [151644]):
            with self.subTest(bad=len(bad)), self.assertRaises(ValueError):
                batch.clean(bad)

    def test_micro_filter(self):
        old = {f'{k}-{n}': n for n in range(56) for k in ('A', 'B')}
        kept = select_tapes('micro-AB', old)
        self.assertEqual(set(kept), {f'B-{i}' for i in range(56)})
        with self.assertRaises(ValueError):
            select_tapes('full-B', old)

    def test_sharding(self):
        jobs = {f'B-{n}': {'ids': [10] * 1200} for n in range(10)}
        planned = list(batch.batches(jobs, ['B-0'], 'B'))
        self.assertEqual([len(x) for x in planned], [8, 1])
        self.assertNotIn('B-0', sum(planned, []))
        with self.assertRaises(ValueError):
            list(batch.batches(jobs, ['B-100'], 'B'))
        with self.assertRaises(ValueError):
            list(batch.batches(jobs, [], 'A'))
        with self.assertRaises(ValueError):
            list(batch.batches({'B-x': {'ids': [0] * 3873}}, [], 'B'))


class Comparisons(unittest.TestCase):
    def test_alignment_and_symmetry(self):
        for a, b in [([4, 2], [2, 4]), ([4, 1], [3, 1]), ([1, 1], [1, 0]),
                     (None, [2, 2]), ([2, 1], [2, 1]), ([0, 3], [4, 1])]:
            out = analysis.pair_row(a, b)
            orig = pair(a, b)
            self.assertEqual(out['order'], orig['order'])
            self.assertEqual(out['delta'], orig['gap'])
            if a is not None:
                self.assertEqual(out['delta'], -analysis.pair_row(b, a)['delta'])

    def test_raw_tie_vs_cancellation(self):
        a = analysis.pair_row([2, 2], [1, 3])
        b = analysis.pair_row([4, 3], [4, 3])
        self.assertEqual((a['order'], a['delta']), ('tie', 1))
        self.assertEqual((b['order'], b['delta']), ('opposite', 0))

    def test_counts(self):
        rows = [analysis.pair_row(*x) for x in (
            ([1, 0], [0, 1]), ([4, 0], [3, 0]), ([3, 3], [3, 3]), (None, [2, 3]))]
        labels = {i: {'winner': 0} for i in range(4)}
        stats = analysis.summarize_set(range(4), rows, labels, True, True)
        self.assertEqual([stats[k] for k in ('same', 'opposite', 'tie', 'invalid')], [1]*4)
        self.assertEqual(stats['correct'], 2)
        self.assertEqual(stats['both_orders_right'], 1)
        self.assertEqual(stats['mean_abs'], .5)
        self.assertEqual(stats['wide_opposite_rate'], .5)

    def test_consensus_is_not_a_tie(self):
        out = vote_stats([(0., (1, 1)), (None, (-1, -1)), (-2., (-1, -1)),
                          (1., (0, 1)), (2., (1, -1))])
        self.assertEqual([out[k] for k in ('reviewed', 'strict_n', 'tie', 'miss', 'hit', 'half')],
                         [5, 3, 1, 1, 1, 1.5])

    def test_graph_complete_and_restricted(self):
        candidates, edges, rows = {}, {}, {}
        for g in range(15):
            for j in range(7):
                token = str(j) if g < 10 and j < 6 else str(j) * 2501
                candidates[g, j] = dict(group=g, panel='pool', slot=j, text=token)
            for i, j in combinations(range(7), 2):
                edges[g, i, j] = dict(panel='pool', group=g, slots=[i, j])
                rows[g, i, j] = dict(delta=(i - j) / 10)
        totals, by = analysis.review_pool(candidates, edges, rows, True)
        self.assertEqual(totals['feasible']['dual'], 10)
        self.assertEqual(totals['all']['legal_global'], 0)
        self.assertEqual(by[0]['constrained'], [5, 0])
        rows[0, 0, 6]['delta'] = None
        totals, by = analysis.review_pool(candidates, edges, rows, True)
        self.assertFalse(by[0]['complete'])
        self.assertEqual(totals['feasible']['dual'], 9)

    def test_cluster_weighting(self):
        src = [('a', False, True)] * 3 + [('b', True, False)]
        a = analysis.cluster_difference(src, 500)
        self.assertEqual(a, analysis.cluster_difference(src[::-1], 500))
        self.assertEqual((a['clusters'], a['delta'], a['ci95']), (2, .5, [-1., 1.]))

    def test_transition_counts(self):
        a = {'sources': {'u': True, 'v': False, 'w': False}}
        b = {'sources': {'u': False, 'v': True, 'w': True}}
        x = analysis.transitions(a, b, {})['sources']
        self.assertEqual((x['gain'], x['loss'], x['net'], x['clusters']), (2, 1, 1, 3))
        self.assertEqual(x['paired_exact_two_sided'], 1.)


if __name__ == '__main__':
    unittest.main()
