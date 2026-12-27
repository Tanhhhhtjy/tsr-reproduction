"""Independently reconstruct every prompt and response using the inference tokenizer on CPU."""
from pathlib import Path
import os
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import B, OUT, SOUP, arm_dir, inputs, load, pin, put, receipt, sha
from runtime import MODEL, digest, messages, prompt_hash
from transformers import AutoTokenizer
import pyarrow.parquet as pq


def main():
    assert os.environ.get('CUDA_VISIBLE_DEVICES') == ''
    spec = inputs()
    source = load(B/'evaluation-plan.json')['generation_retention']['source_pins']['GSM8K']
    questions = pq.read_table(source['path'], columns=['question']).column('question').to_pylist()
    tokenizer = AutoTokenizer.from_pretrained(str(MODEL), local_files_only=True)
    assert tokenizer.eos_token_id == spec['decode']['eos_token_id']
    assert len(spec['rows']) == 200
    indexes = {str(r['index']) for r in spec['rows']}
    checks = {}
    for arm in ('B0', 'PL', 'P', 'L'):
        is_parent = arm in ('P','L')
        root = OUT if is_parent else SOUP
        if is_parent:
            complete = load(arm_dir(arm)/'generation-complete.json')
            assert complete['arm'] == arm and complete['records'] == 200
            assert set(complete['hashes']) == indexes
        assert {p.stem for p in (root/'retention'/arm/'GSM8K').glob('*.json')} == indexes
        hashes = {}
        for row in spec['rows']:
            i = row['index']
            q = questions[i]
            p = root/'retention'/arm/'GSM8K'/f'{i}.json'
            if is_parent:
                pin(p, complete['hashes'][str(i)])
            raw = load(p)
            assert (arm, 'GSM8K', i) == (raw['arm'], raw['task'], raw['index'])
            assert raw['question_sha256'] == row['question_sha256'] == prompt_hash({'prompt': q})
            assert raw['input_ids_sha256'] == row['input_ids_sha256'] == digest(messages(tokenizer, {'prompt': q}, 'replay'))
            ids = raw['output_ids']
            assert digest(ids) == raw['output_ids_sha256'] and 0 < len(ids) == raw['new_tokens'] <= 1024
            eos = ids[-1] == tokenizer.eos_token_id
            assert raw['eos'] == eos and raw['cap_hit'] == (not eos)
            assert tokenizer.eos_token_id not in ids[:-1] and (eos or len(ids) == 1024)
            assert tokenizer.decode(ids, skip_special_tokens=True) == raw['text']
            if is_parent:
                assert raw['modelpin'] == spec['parents'][arm]['weights']
            hashes[str(i)] = sha(p)
        checks[arm] = hashes
    result = dict(verified=True, rows_per_arm=200, verified_receipts=800, hashes=checks,
                  tokenizer=str(MODEL), gpu_used=False, verifier_sha256=sha(Path(__file__)))
    dest = OUT/'token-verification.json'
    if dest.exists():
        assert result == load(dest)
    else:
        put(dest, result)


if __name__ == '__main__':
    main()
