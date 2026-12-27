"""CPU-only replay for a signed BlindCheck batch. It never prints input text or votes."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import layout
import independent


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4194304), b''):
            h.update(chunk)
    return h.hexdigest()


def read_record(item, tape, route, interface):
    """tape is the pre-softmax tensor [steps, vocab] on CPU, never teacher-forced."""
    import torch
    seq = item['ids']
    cap = layout.LIMITS[route]
    require(0 < len(seq) <= cap and cap == item['cap'], 'length')
    require(not set(seq[:-1]).intersection(layout.END), 'internal EOS')
    eos = seq[-1] in layout.END
    require(item['stop'] == ('EOS' if eos else 'CAP') and (eos or len(seq) == cap), 'stop')
    require(tape.shape == (len(seq), 152064) and str(tape.dtype) == item['dtype'], 'tensor')
    require(bool(torch.isfinite(tape).all()) and tape.argmax(1).tolist() == seq, 'natural decode')
    pos = interface.coordinates(route, seq)
    external = independent.marker_ids(
        route, seq, lambda ids: interface.tk.backend_tokenizer.decode(ids, skip_special_tokens=False))
    require(pos == external, 'independent marker mismatch')
    scores = []
    for j in pos or ():
        row = tape[j].double().numpy()
        score = layout.entry(seq[j], row)
        alt = independent.read_logits(row)
        require(max(abs(alt[k] - score[k]) for k in score) <= 1e-11, 'utility mismatch')
        scores.append(score)
    return dict(stop=item['stop'], n=len(seq), coords=pos, scores=scores or None,
                nonempty=bool(interface.decode(seq[:-1] if eos else seq).strip()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Private engineering run root, containing protocol.json')
    parser.add_argument('model', type=Path, help='Local original tokenizer directory')
    parser.add_argument('stage', choices=['micro-Q', 'micro-AB', 'full-Q', 'full-A', 'full-B'])
    parser.add_argument('--continuation', action='store_true',
                        help='Use the separately authorized Q/B-only stage. No full-A data.')
    args = parser.parse_args()
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    os.environ['HF_HUB_OFFLINE'] = '1'
    import torch
    from safetensors import safe_open
    torch.set_num_threads(1)
    src = args.root
    expected = json.loads((src / 'freeze.json').read_bytes())['protocol']
    require(digest(src / 'protocol.json') == expected, 'protocol')
    spec = json.loads((src / 'protocol.json').read_bytes())
    require(spec['messages'] == layout.PROMPTS, 'prompt version')
    for filename in ('tokenizer.json', 'tokenizer_config.json'):
        require(digest(args.model / filename) == spec['assets']['files'][filename][0], 'tokenizer')
    tk = layout.Interface(layout.load_tokenizer(args.model))
    path = src / 'run'
    if args.continuation:
        require(args.stage in ('full-Q', 'full-B'), 'only the remaining Q/B batches')
        path = src / 'route-b'
        ref = json.loads(Path(__file__).with_name('manifest-stage2.json').read_bytes())
        second = digest(path / 'protocol.json')
        require(expected == ref['original'] and second == ref['continuation'], 'continuation')
        require(digest(path / 'seals' / (args.stage + '.json')) == ref['seals'][args.stage],
                'continuation seal')
    seal = json.loads((path / 'seals' / (args.stage + '.json')).read_bytes())
    require(seal['stage'] == args.stage and seal['protocol'] == expected, 'stage')
    if args.continuation:
        require(seal['stage2'] == second, 'incorrect continuation protocol')
    file = path / 'inputs' / args.stage / 'manifest.json'
    require(digest(file) == seal['manifest'], 'manifest')
    manifest = json.loads(file.read_bytes())
    index = path / 'seals' / (args.stage + '-readings.json')
    require(digest(index) == seal['readings_sha'], 'reading seal')
    saved = json.loads(index.read_bytes())
    require(set(manifest['batches']) == set(seal['batch_receipts']), 'batch coverage')
    counts, seen = Counter(), set()
    for group, hash_value in seal['batch_receipts'].items():
        batch = path / 'raw' / args.stage / group
        file = batch / 'receipt.json'
        require(digest(file) == hash_value, 'receipt')
        receipt = json.loads(file.read_bytes())
        require(receipt['protocol'] == expected and receipt['batch'] == group, 'batch')
        if args.continuation:
            require(receipt['stage2'] == second and receipt['route'] == args.stage[-1],
                    'wrong continuation batch')
        pack = path / 'inputs' / args.stage / (group + '.json')
        require(digest(pack) == manifest['batches'][group]['sha'] == receipt['input'], 'input')
        arrays = dict(json.loads(pack.read_bytes())['items'])
        require(arrays.keys() == receipt['rows'].keys(), 'rows')
        for key, rec in receipt['rows'].items():
            require(key not in seen and key[0] == receipt['route'], 'duplicate or wrong route')
            seen.add(key)
            inp = arrays[key]
            require(layout.signature(inp['ids'], inp['mask']) == rec['layout'], 'physical input')
            file = batch / (key + '.safetensors')
            require(digest(file) == rec['logits_sha256'], 'logits')
            with safe_open(file, framework='pt', device='cpu') as stream:
                fresh = read_record(rec, stream.get_tensor('logits'), key[0], tk)
            for name, value in fresh.items():
                require(json.loads(json.dumps(value)) == saved[key][name], 'stored value differs')
            counts[key[0]] += 1
            counts['scored'] += int(bool(fresh['scores']))
            counts['cap'] += int(fresh['stop'] == 'CAP')
    require(seen == saved.keys() and len(seen) == seal['n'], 'coverage')
    print(json.dumps(dict(stage=args.stage, protocol=expected, counts=counts, verified=True)))


if __name__ == '__main__':
    main()
