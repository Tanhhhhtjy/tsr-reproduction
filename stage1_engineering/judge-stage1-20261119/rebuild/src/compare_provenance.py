"""Verify core archive and merge provenance using immutable git blobs, without checkout."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

B = Path(__file__).resolve().parents[1]
repo = B.parents[2] / 'tsr-reproduction'
archive = repo / 'experiments/tsr-best-cap2500-judge0-20261113/runs/tsr-llama31-8b-cap2500-judge0-1113a'
frozen = B / 'src/frozen'
commit = 'a9aaafb158cd2068c84ef961db0340c9decc1ad4'


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def merged(path):
    return subprocess.check_output(['git', '-C', str(repo), 'cat-file', 'blob', f'{commit}:{path}'])


def extracted_function(content, name, scope):
    function = next(n for n in ast.walk(ast.parse(content)) if isinstance(n, ast.FunctionDef) and n.name == name)
    function.decorator_list = []
    exec(compile(ast.Module(body=[function], type_ignores=[]), '<extracted BOS function>', 'exec'), scope)
    return scope[name]


manifest = json.loads((archive / 'provenance/source-sha256.json').read_bytes())
files = []
for src, dest in [('build_pairs','build_best_pairs'), ('length_pairing','length_pairing'),
                  ('score_validation','score_validation'), ('inference_sampling','inference_sampling')]:
    local = f'src/{src}.py'
    blob_path = f'tsr/{dest}.py'
    native = (archive / 'source_snapshot' / local).read_bytes()
    if native != merged(blob_path) or native != (frozen / local).read_bytes() or sha(native) != manifest[local]:
        raise ValueError(f'core source comparison failed for {local}')
    files.append(dict(archive='source_snapshot/' + local, merged=blob_path,
                      executed='src/frozen/' + local, bytes=len(native), sha256=sha(native)))

native_path = 'third_party/TSR/alignment-handbook/scripts/run_dpo.py'
merge_path = 'alignment-handbook/src/alignment/dpo_trainer.py'
native = (frozen / native_path).read_bytes()
published = merged(merge_path)
if sha(native) != manifest[native_path]:
    raise ValueError('archive digest does not bind the DPO input formatter')


def base_tokenizer(features, processing_class, max_prompt_length, max_completion_length, add_special_tokens):
    if (max_prompt_length, max_completion_length, add_special_tokens) != (512, 1024, False):
        raise ValueError('wrapped tokenizer arguments changed')
    return deepcopy(features)


left = extracted_function(native, '_tokenize_row_with_bos', {'_orig_tokenize_row':base_tokenizer})
right = extracted_function(published, 'tokenize_row', {'DPOTrainer':SimpleNamespace(tokenize_row=base_tokenizer)})
cases = []
for bos, tokens in [(None, []), (None,[23]), (7,[]), (7,[7,23]), (7,[23,7]), (7,[23]*512)]:
    original = dict(prompt_input_ids=tokens, chosen_input_ids=[2,3], rejected_input_ids=[4,5])
    args = original, SimpleNamespace(bos_token_id=bos), 512, 1024, False
    first, second = left(*args), right(*args)
    target = original.copy()
    target['prompt_input_ids'] = ([bos] if bos is not None and tokens[:1] != [bos] else []) + tokens
    if first != second or first != target:
        raise ValueError('DPO BOS behavior differs')
    cases.append(dict(bos=bos, input_length=len(tokens), output_length=len(first['prompt_input_ids']),
                      first_two=first['prompt_input_ids'][:2], identical=True))
plan = archive / 'provenance/run-plan.json'
evidence = dict(run_id=(B/'run-id.txt').read_text().strip(), archive=archive.name, merge_commit=commit,
                run_plan_sha256=sha(plan.read_bytes()), core_files=files,
                dpo_bos=dict(archive_source=native_path, archive_sha256=sha(native),
                             merged=merge_path, merged_sha256=sha(published), behavioral_checks=cases))
(B/'provenance-comparison.json').write_text(json.dumps(evidence, indent=2)+'\n')
print('4 core files byte-identical, 6 DPO BOS boundary cases match')
