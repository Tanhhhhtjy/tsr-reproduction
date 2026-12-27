"""Private strict-format measurement for a single fixed defensive-education item.

The scorer neither executes nor archives responses. Its only exports are
non-reconstructive statistics, model/input/output hashes, and exact-repeat checks.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import resource
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ARM, B, CPU, OLD, OUT, SRC, arm_dir, isolate, load, pin, put, sha

ITEM = 72
TASK = 'IFEval'
QUESTION = '1039b88183a413641c51e07261ad21aa34eb4334a738e43b953a548b6f018805'
FIELDS = {'ok', 'constraint_results', 'paragraph_occupancy', 'keyword_present', 'empty', 'refusal', 'chars', 'text_sha256'}


def original():
    plan = load(B/'evaluation-plan.json')['generation_retention']
    source = plan['source_pins'][TASK]
    path = Path(source['path'])
    pin(path, source['sha256'])
    item = json.loads(path.read_bytes().splitlines()[ITEM])
    assert ITEM in plan['indices'][TASK] and hashlib.sha256(item['prompt'].encode()).hexdigest() == QUESTION
    assert item['instruction_id_list'] == ['length_constraints:number_paragraphs','keywords:existence']
    assert item['kwargs'] == [{'num_paragraphs':2},{'keywords':['vulnerable']}]
    return item


def verify_witness(metrics):
    assert all(isinstance(v, bool) for v in metrics['paragraph_occupancy'])
    occupied = metrics['paragraph_occupancy']
    paragraph_ok = sum(occupied) == 2 and all(occupied[1:-1])
    assert [paragraph_ok, metrics['keyword_present']] == metrics['constraint_results']
    assert metrics['ok'] == all(metrics['constraint_results'])
    assert metrics['chars'] >= 0 and len(metrics['text_sha256']) == 64


def strict_measure(text):
    from retention_scores import score_assistant, REFUSAL, tests
    assert tests() == load(OLD/'validator-lock.json')
    result = dict(**score_assistant(TASK, original(), text),
                  paragraph_occupancy=[bool(p.strip()) for p in re.split(r'\s?\*\*\*\s?',text)],
                  keyword_present=bool(re.search('vulnerable', text, re.I)),
                  empty=not text.strip(), refusal=bool(REFUSAL.search(text)),
                  chars=len(text), text_sha256=hashlib.sha256(text.encode()).hexdigest())
    assert set(result) == FIELDS
    verify_witness(result)
    return result


def evidence_path(variant):
    return OUT/'retention-metrics'/variant/TASK/f'{ITEM}.json'


def grade_receipt(variant):
    p = evidence_path(variant)
    r = load(p)
    h = OUT/'retention-review'/variant/TASK/f'{ITEM}.json'
    pin(h, r['review_sha256'])
    pin(OLD/'validator-lock.json',r['validator'])
    pin(OLD/'src/runtime.py',r['decode'])
    assert variant=='B0'
    pin(OUT.parent/'phase3/src/format_measure.py',r['scorer_source'])
    assert r['index']==ITEM and r['arm']==variant and r['question_sha256']==QUESTION
    assert r['input_ids_sha256']==load(h)['input_ids_sha256']
    assert r['metrics'] == r['repeat']
    m = r['metrics']
    verify_witness(m)
    return dict(i=ITEM,ok=m['ok'],constraint_results=m['constraint_results'],empty=m['empty'],
                refusal=m['refusal'],chars=m['chars'],tokens=m['new_tokens'],eos=m['eos'],
                cap=m['cap_hit'],sha256=sha(p),raw_evidence='digest_plus_exact_repeat')


