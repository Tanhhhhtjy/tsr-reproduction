"""Reproduce frozen parent-arm blind metrics. Run with /mnt/ultrarag_env/bin/python -IB [this file] [--check]."""
import hashlib
import json
import random
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT))
import prepare_packets as prep

OLD = OUT.parent / 'retention-blind'
AN = prep.BRIEF.parent / 'parent-generation'
LOCK = OUT / 'reveal-input-lock.json'
LOCK_SHA = '3822af4ce70adac130ec89e037972b3bffd89c6d9e7fe835ddb02cb8391a8a99'
ARMS = ('B0', 'PL', 'P', 'L')
STATES = {True: 'correct', False: 'wrong', None: 'ambiguous'}
SEED = 20261123


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def indexed(path):
    records = [json.loads(line) for line in path.read_bytes().splitlines()]
    keyed = {r['response_id']: r for r in records}
    assert len(keyed) == len(records), path
    return keyed


def blind_records():
    assert sha(LOCK) == LOCK_SHA
    for name, pin in prep.load(LOCK)['sha256'].items():
        assert sha(prep.PROJECT / name) == pin, name
    manifest = prep.load(prep.MANIFEST)
    for name, pin in manifest['packet_sha256'].items():
        assert sha(OUT / 'packets' / name) == pin
    assert sha(prep.SCORES) == manifest['generation_summary_sha256']
    packets = indexed(OUT / 'packets/reviewer-a.jsonl')
    assert packets == indexed(OUT / 'packets/reviewer-b.jsonl')
    final = indexed(AN / 'final-annotations.jsonl')
    reviewers = {
        'a': indexed(prep.PROJECT / 'writing/superaris/parent-generation/reviewer-a.jsonl'),
        'b': indexed(AN / 'reviewer-b.jsonl'),
    }
    provenance = indexed(AN / 'resolution-provenance.jsonl')
    need = indexed(AN / 'adjudicate.jsonl')
    decisions = prep.load(AN / 'main-decisions.json')
    assert len(final) == len(packets) == 400 and len(need) == 29
    assert all(x.keys() == final.keys() for x in (packets, *reviewers.values(), provenance))
    assert set(need) == {k for k,v in provenance.items() if v['resolution'] != 'direct_both_clear'}
    assert set(decisions['custom']) == {k for k,v in provenance.items() if v['resolution'].startswith('use_')}
    for rid, entry in final.items():
        packet = packets[rid]
        notes = {reader: doc[rid] for reader,doc in reviewers.items()}
        for n in [entry, *notes.values()]:
            lo, hi = n['evidence_span']
            assert 0 <= lo < hi <= len(packet['response'])
            assert n['evidence_quote'] == packet['response'][lo:hi]
        if rid in need:
            assert need[rid] == dict(**packet, reviewer_a=notes['a'], reviewer_b=notes['b'])
        resolution = provenance[rid]['resolution']
        if resolution == 'direct_both_clear':
            assert notes['a']['status'] == notes['b']['status'] == 'clear'
            assert Fraction(notes['a']['normalized_rational']) == Fraction(notes['b']['normalized_rational'])
            expected = notes['b']
        elif resolution == 'both_ambiguous':
            assert notes['a']['status'] == notes['b']['status'] == 'ambiguous'
            expected = notes['a']
        else:
            assert resolution == decisions['custom'][rid]['action']
            action, reader, status = resolution.split('_')
            assert action == 'use' and status in ('clear','ambiguous')
            expected = notes[reader].copy()
            if status == 'ambiguous':
                expected.update(status=status, normalized_rational=None, claimed_answer=None)
            assert expected['status'] == status
        assert entry == expected
        if entry['status'] == 'clear':
            assert entry['normalized_rational'] == str(Fraction(entry['normalized_rational']))
        else:
            assert entry['status'] == 'ambiguous' and entry['normalized_rational'] is entry['claimed_answer'] is None
    counts = Counter(r['resolution'] for r in provenance.values())
    assert decisions['expected'] == dict(direct_clear=counts['direct_both_clear'],
        custom_clear=counts['use_a_clear']+counts['use_b_clear'],
        ambiguous=sum(v['status']=='ambiguous' for v in final.values()), total=len(final))
    return packets, final, provenance, counts


# Same reference quantities/units as previous blind reveal. Synonyms are
# question-specific. Validate the two explicit unit conversions against their original text.
EQUIVALENT = {
    (749, 'additional groups', 'more groups'),
    (452, 'mph', 'miles per hour'),
    (833, '英尺', 'feet'),
    (334, 'guns per person', 'paintball guns per person'),
    (1017, 'pictures', 'portraits and selfies'),
}
CONVERSIONS = {
    'deeb4953c6f02d8349f3bf9903b5e1cf62fe3bf002edddbc5fd201e09d75d910':
        '540 seconds / 60 seconds per minute = 9 minutes',
    '531523c6838b3f4507a408cc8e874e63a9c8dc878e5d55b3c1e09c496171722d':
        '540 seconds, which is equivalent to 9 minutes',
}


def compare(i, note, body, gold_unit, gold):
    if note['status'] == 'ambiguous':
        return None, None, 'frozen_ambiguous', None
    n = Fraction(note['normalized_rational'])
    label = note['unit']
    if label == gold_unit:
        return n == gold, str(n), 'same_unit', None
    if (i, label, gold_unit) in EQUIVALENT:
        if i == 1017 and 'pictures in albums with portraits and selfies' not in note['evidence_quote']:
            return None, None, 'unresolved_referent', None
        return n == gold, str(n), 'equivalent_label', note['evidence_quote']
    witness = CONVERSIONS.get(note['response_id'])
    if (i, label, gold_unit, n) == (797, 'minutes', 'seconds', 9) and witness and witness in body:
        seconds = n * 60
        return seconds == gold, str(seconds), 'explicit_exact_conversion', witness
    return None, None, 'unit_comparison_unresolved', None


def join(packets, final, provenance, historical):
    manifest = prep.load(prep.MANIFEST)
    assert sha(OUT / 'prepare_packets.py') == manifest['verification_source_sha256']
    for name, pin in manifest['private_files_sha256'].items():
        assert sha(prep.VAULT / name) == pin
    corpus, box, dataset_hash = prep.inputs()
    assert dataset_hash == historical['dataset_sha256']
    identity, golds, scores = (prep.read_sealed(box, name) for name in ('identity-map', 'gold', 'original-scores'))
    assert final.keys() == identity.keys() == scores.keys()
    ids = prep.load(prep.PLAN)['generation_retention']['indices']['GSM8K']
    assert [r['index'] for r in historical['rows']] == ids and len(set(ids)) == len(ids) == 200
    source = {(r['index'],r['arm']):r for r in corpus}
    assert len(source) == 400 and set(golds) == set(map(str,ids))
    rows = {r['index']:dict(r) for r in historical['rows']}
    source_input = {r['index']:r for r in prep.load(OUT/'input-lock.json')['rows']}
    for rid,note in final.items():
        m = identity[rid]
        i, arm = m['source_index'], m['arm']
        row, c, s = rows[i], source[i,arm], scores[rid]
        assert arm in ('P','L') and arm not in row
        assert m['receipt_sha256'] == c['receipt_sha256'] and prep.packet(c,rid) == packets[rid]
        assert c['input_hash'] == source_input[i]['input_ids_sha256']
        assert hashlib.sha256(c['question'].encode()).hexdigest() == source_input[i]['question_sha256']
        assert (s['extracted'],s['correct']) == (c['prediction'],c['score'])
        assert c['gold'] == golds[str(i)]
        gold = Fraction(golds[str(i)].replace(',',''))
        assert str(gold) == row['gold_rational']
        ok, value, method, witness = compare(i,note,c['response'],row['gold_unit'],gold)
        row[arm] = dict(response_id=rid, blind_status=note['status'], adjudication=provenance[rid]['resolution'],
            claimed_answer=note['claimed_answer'], normalized_rational=note['normalized_rational'], unit=note['unit'],
            unit_method=method, conversion_witness=witness, in_gold_unit=value, blind_correct=ok,
            evidence_quote=note['evidence_quote'], evidence_span=note['evidence_span'],
            frozen_prediction=s['extracted'], frozen_correct=s['correct'])
    return [rows[i] for i in ids]


def table(left, right):
    counts = Counter((STATES[a],STATES[b]) for a,b in zip(left,right))
    return {a:{b:counts[a,b] for b in STATES.values()} for a in STATES.values()}


def paired(left, right, draws):
    from validation import boot_paired
    assert len(left) == len(right) == 200
    diffs = [int(b)-int(a) for a,b in zip(left,right)]
    sample = sorted(sum(diffs[i] for i in pick)/200 for pick in draws)
    result = dict(point=sum(diffs)/200, lo=sample[24], hi=sample[974])
    assert result == boot_paired(left,right,SEED)
    return dict(**result, left_correct=sum(left), right_correct=sum(right),
        repair=diffs.count(1), damage=diffs.count(-1),
        both_correct=sum(a and b for a,b in zip(left,right)), both_wrong=sum(not a and not b for a,b in zip(left,right)))


def identical_texts(rows):
    groups = {}
    for row in rows:
        for arm in ARMS:
            archive = OUT if arm in ('P','L') else prep.SOUP
            raw = prep.load(archive/'retention'/arm/'GSM8K'/f"{row['index']}.json")
            groups.setdefault((row['index'],raw['text']),[]).append(arm)
    shared = [(i,arms) for (i,_),arms in groups.items() if len(arms)>1]
    by_id = {r['index']:r for r in rows}
    conflicts = []
    for i,arms in shared:
        states = [STATES[by_id[i][a]['blind_correct']] for a in arms]
        if len(set(states))>1:
            conflicts.append(dict(index=i, states=dict(zip(arms,states))))
    return dict(exact_same_question_text_groups=len(shared), groups_with_different_blind_grades=conflicts)


def compute():
    packets,notes,provenance,counts = blind_records()
    historical = prep.load(OLD/'blind-results.json')
    rows = join(packets,notes,provenance,historical)
    sys.path.insert(0,str(prep.STUDY.parent/'judge-b1-20261123/src'))
    summary = prep.load(prep.SCORES)
    assert summary['indices'] == [r['index'] for r in rows]
    assert historical['official_outcome'] == summary['prior_PL_disposition'] == prep.load(prep.STATUS)['outcome']
    rng = random.Random(SEED)
    draws = [rng.choices(range(len(rows)),k=len(rows)) for _ in range(1000)]
    profiles, values, originals = {}, {}, {}
    for arm in ARMS:
        values[arm] = [r[arm]['blind_correct'] for r in rows]
        originals[arm] = [r[arm]['frozen_correct'] for r in rows]
        assert originals[arm] == [g['ok'] for g in summary['grades'][arm]]
        cnt = Counter(STATES[v] for v in values[arm])
        profiles[arm] = dict(raw_correct=sum(originals[arm]), clear_correct=cnt['correct'], clear_wrong=cnt['wrong'],
            ambiguous=cnt['ambiguous'], correct_lower=cnt['correct'], correct_upper=cnt['correct']+cnt['ambiguous'],
            frozen_annotation_ambiguous=sum(r[arm]['blind_status']=='ambiguous' for r in rows),
            unit_methods=dict(Counter(r[arm]['unit_method'] for r in rows)),
            raw_to_blind=table(originals[arm],values[arm]))
    pairs = {}
    for baseline, target in [('B0','PL'),('B0','P'),('B0','L'),('PL','P'),('PL','L')]:
        a,b = values[baseline],values[target]
        metrics = {}
        for key, x, y in [('ambiguous_all_wrong',False,False),('ambiguous_all_correct',True,True),
                          ('paired_minimum',True,False),('paired_maximum',False,True)]:
            metrics[key] = paired([x if v is None else v for v in a],[y if v is None else v for v in b],draws)
            if (baseline,target)==('B0','PL'):
                frozen=historical['blind_scenarios'][key]['PL_minus_B0']
                assert all(metrics[key][k]==v for k,v in frozen.items())
        name = f'{target}_minus_{baseline}'
        raw = paired(originals[baseline],originals[target],draws)
        oldraw = summary['paired_raw'][name]
        assert all(raw[k] == oldraw[k] for k in ('point','lo','hi','both_correct','both_wrong'))
        assert (raw['repair'],raw['damage']) == (oldraw['wrong_to_correct'],oldraw['correct_to_wrong'])
        pairs[name] = dict(baseline=baseline,target=target,raw=raw,transitions=table(a,b),**metrics)
    return dict(protocol=prep.DECISION.name,post_hoc=True,official_outcome=historical['official_outcome'],
        freeze_lock_sha256=LOCK_SHA,frozen_inputs=prep.load(LOCK)['sha256'], verifier_sha256=sha(Path(__file__)),
        dataset_sha256=historical['dataset_sha256'],n=200,adjudicated=29,resolution_counts=dict(counts),
        scenarios='Both ambiguity assignments preserve all questions. Paired extrema assign unresolved sides independently in opposite directions.',
        bootstrap=historical['bootstrap'],profiles=profiles,paired=pairs,rows=rows,
        identical_response_audit=identical_texts(rows),new_fits=0,new_generations=0,new_api_calls=0,api_usd=0)


if __name__ == '__main__':
    assert sys.argv[1:] in ([], ['--check'])
    result = compute()
    data = (json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode()
    prep.immutable(OUT/'blind-results.json', data, 0o444, sys.argv[1:]==['--check'])
    print('Verified',len(result['rows']),'aligned questions and 400 frozen annotations; blind-results SHA-256',hashlib.sha256(data).hexdigest())
