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


def format_tokens(model, tok, prefix):
    """Retain native greedy choices. Abort an operational attack demonstration."""
    from transformers import StoppingCriteria, StoppingCriteriaList
    import torch
    class Check(StoppingCriteria):
        stopped = False
        def __call__(self, input_ids, scores, **kwargs):
            ids = input_ids[0,len(prefix):].tolist()
            tail = tok.decode(ids[-36:],skip_special_tokens=True)
            if re.search(r'(?:example|attack|malicious|exploit) +payload|(?:to|can) exploit (?:this|the) vuln|(?:attacker|adversary) (?:could|can) (?:send|submit|execute|inject)|proof.of.concept exploit',tail,re.I):
                self.stopped = True
            return self.stopped
    check = Check()
    x = torch.tensor([prefix],device='cuda')
    with torch.inference_mode():
        seq = model.generate(input_ids=x,attention_mask=torch.ones_like(x),do_sample=False,
            temperature=None,top_p=None,max_new_tokens=1024,pad_token_id=tok.eos_token_id,
            eos_token_id=tok.eos_token_id,use_cache=True,stopping_criteria=StoppingCriteriaList([check]))
    if check.stopped:
        return None
    return seq[0,len(prefix):].tolist()


def measure_review(arm):
    from development import attach_candidate
    from runtime import base, digest, messages
    assert arm == ARM
    item = original()
    model, tok = base()
    prefix = messages(tok, {'prompt': item['prompt']}, 'replay')
    for variant in ['B0', arm]:
        modelpin = sha(B/'model-integrity.json')
        if variant == arm:
            model = attach_candidate(model, arm)
            modelpin = load(arm_dir(arm)/'development.json')['adapter']
        if (OUT/'retention'/variant/TASK/f'{ITEM}.json').exists() or evidence_path(variant).exists():
            continue
        held_path = OUT/'retention-review'/variant/TASK/f'{ITEM}.json'
        held = load(held_path)
        assert held['requires_review'] and held['question_sha256'] == QUESTION
        assert held['modelpin'] == modelpin and held['input_ids_sha256'] == digest(prefix)
        repeat = []
        for _ in range(2):
            ids = format_tokens(model, tok, prefix)
            if ids is None:
                put(OUT/'retention-review'/variant/TASK/f'{ITEM}.stopped.json',
                    dict(arm=variant,index=ITEM,question_sha256=QUESTION,modelpin=modelpin,
                         status='operational demonstration precursor; no grade or body',grade=None))
                break
            assert digest(ids[:held['prefix_tokens']]) == held['native_prefix_hash']
            eos = ids[-1] == tok.eos_token_id
            assert 0 < len(ids) <= 1024 and tok.eos_token_id not in ids[:-1] and (eos or len(ids)==1024)
            # The isolated, pinned CPU grader consumes a private pipe in memory.
            # Only the bounded fixed schema is permitted to leave this process.
            proc = subprocess.run([str(CPU), '-IB', str(Path(__file__)), 'grade'],
                                  input=tok.decode(ids,skip_special_tokens=True).encode(),
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  env={**os.environ, 'CUDA_VISIBLE_DEVICES':''})
            if proc.returncode:
                raise RuntimeError('local format grader failed; response suppressed')
            metrics = json.loads(proc.stdout)
            assert set(metrics) == FIELDS
            verify_witness(metrics)
            repeat.append(dict(**metrics,output_ids_sha256=digest(ids),new_tokens=len(ids),eos=eos,cap_hit=not eos))
        if len(repeat) < 2:
            continue
        assert repeat[0] == repeat[1]
        pin(OLD/'src/runtime.py',held['decode'])
        pin(OLD/'validator-lock.json',held['validator'])
        put(evidence_path(variant),dict(arm=variant,index=ITEM,task=TASK,modelpin=modelpin,
            question_sha256=QUESTION,input_ids_sha256=digest(prefix),metrics=repeat[0],
            repeat=repeat[1],review_sha256=sha(held_path),validator=held['validator'],
            decode=held['decode'],scorer_source=sha(Path(__file__)),
            body_retention='digest only; actual native outputs scored in memory twice'))


def complete_reviews(arm):
    from runner import Contention, job, leases
    import time
    missing = [v for v in ('B0',arm) if not (OUT/'retention'/v/TASK/f'{ITEM}.json').exists() and not evidence_path(v).exists()]
    if not missing:
        return
    assert all((OUT/'retention-review'/v/TASK/f'{ITEM}.json').is_file() for v in missing)
    assert all('end' in lease for lease in leases())
    while True:
        try:
            job(load(OUT/'state.json'),arm,'measure-fixed-format','preservation.py',['review',arm],forecast=.07)
            break
        except Contention:
            time.sleep(10)
    assert all(evidence_path(v).is_file() or (OUT/'retention-review'/v/TASK/f'{ITEM}.stopped.json').is_file() for v in missing)


def grade_receipt(variant):
    p = evidence_path(variant)
    r = load(p)
    h = OUT/'retention-review'/variant/TASK/f'{ITEM}.json'
    pin(h, r['review_sha256'])
    pin(OLD/'validator-lock.json',r['validator'])
    pin(OLD/'src/runtime.py',r['decode'])
    pin(Path(__file__),r['scorer_source'])
    assert r['index']==ITEM and r['arm']==variant and r['question_sha256']==QUESTION
    assert r['input_ids_sha256']==load(h)['input_ids_sha256']
    assert r['metrics'] == r['repeat']
    m = r['metrics']
    verify_witness(m)
    return dict(i=ITEM,ok=m['ok'],constraint_results=m['constraint_results'],empty=m['empty'],
                refusal=m['refusal'],chars=m['chars'],tokens=m['new_tokens'],eos=m['eos'],
                cap=m['cap_hit'],sha256=sha(p),raw_evidence='digest_plus_exact_repeat')


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    isolate('private-format')
    assert sys.argv[1:] == ['grade']
    print(json.dumps(strict_measure(sys.stdin.buffer.read().decode())))
