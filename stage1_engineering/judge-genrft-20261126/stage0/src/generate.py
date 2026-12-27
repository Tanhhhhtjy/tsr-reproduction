"""A blind, resumable, local-only B0 inference worker."""
import os
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from setup_env import OUT, SRC, SEED, guard, key, load, pin, progress, seal, sha
from runtime import MODEL, base, digest

def run(stage):
    guard(blind=True)
    import torch
    import transformers
    lock_path = OUT / 'inputs/lock.json'
    lock = load(lock_path)
    for name, value in lock['code'].items():
        pin(SRC/name, value)
    data_path = OUT / 'inputs' / f'{stage}.json'
    data = load(data_path)
    pin(lock_path, data['lock_sha256'])
    plan_digest = sha(data_path)
    model, tok = base()
    assert model.__class__.__name__ == 'LlamaForCausalLM'
    assert not getattr(model, '_hf_peft_config_loaded', False)
    assert not any(p.requires_grad or 'lora_' in n for n,p in model.named_parameters())
    assert not model.training and tok.eos_token_id == 128001
    k = 4 if stage == 'B' else 1
    eos = tok.eos_token_id
    settings = dict(do_sample=k == 4, temperature=.6 if k == 4 else None, top_p=.9 if k == 4 else None,
                    top_k=0 if k == 4 else None, num_return_sequences=k, max_new_tokens=192,
                    eos_token_id=eos, pad_token_id=eos, use_cache=True)
    witness = dict(base_path=str(MODEL), model_class=type(model).__name__, adapter_count=0,
                   trainable_parameters=0, weight_and_tokenizer_hashes=lock['base']['verified'],
                   lock_sha256=sha(lock_path), inputs_sha256=plan_digest, torch=torch.__version__,
                   transformers=transformers.__version__, cuda=torch.version.cuda, settings=settings,
                   seed=SEED, hardware=torch.cuda.get_device_name(0))
    seal(OUT/'checks'/f'B0-{stage}.json', witness)
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    def state():
        return bytes(torch.cuda.get_rng_state(0).tolist()).hex()
    manifest = {}
    complete = 0
    computed_new = False
    total = len(data['cases'])*2*k
    for case in data['cases']:
        for order in ('AB','BA'):
            direction = case['orders'][order]
            ids = direction['prefix']
            assert digest(ids) == direction['prefix_sha256']
            name = case['id']+'-'+order+'.json'
            path = OUT/'raw'/stage/name
            if path.exists():
                assert not computed_new, 'non-prefix cache gap'
                r = load(path)
                assert (r['inputs_sha256'], r['prefix_sha256'], r['settings'],len(r['outputs'])) == (plan_digest,digest(ids),settings,k)
                if stage == 'B':
                    assert state() == r['rng_before']
                    torch.cuda.set_rng_state(torch.tensor(list(bytes.fromhex(r['rng_after'])),dtype=torch.uint8),0)
            else:
                computed_new = True
                before = state() if k == 4 else None
                started = time.time()
                x = torch.tensor([ids], device='cuda')
                with torch.inference_mode():
                    sequences = model.generate(input_ids=x,attention_mask=torch.ones_like(x),**settings).cpu().tolist()
                outputs = []
                for draw,seq in enumerate(sequences):
                    assert seq[:len(ids)] == ids
                    tail = seq[len(ids):]
                    stopped = eos in tail
                    if stopped:
                        stop = tail.index(eos)+1
                        assert all(v==eos for v in tail[stop:])
                        tail = tail[:stop]
                    assert stopped or len(tail)==192
                    visible = tail[:-1] if stopped else tail
                    text = tok.decode(visible,skip_special_tokens=False,clean_up_tokenization_spaces=False)
                    outputs.append(dict(draw=draw, ids=tail, ids_sha256=digest(tail), text=text, text_sha256=key(text),
                                        stop='eos' if stopped else 'max_tokens'))
                seal(path,dict(id=case['id'],order=order,inputs_sha256=plan_digest,prefix_sha256=digest(ids),
                               settings=settings,outputs=outputs,seed=SEED,rng_before=before,rng_after=state() if k==4 else None,
                               started=started,ended=time.time(),uuid=os.environ['CUDA_VISIBLE_DEVICES']))
            manifest[name] = sha(path)
            complete += k
            progress('blind_generation_'+stage,complete,total,next_action='score_after_all_directions')
    assert len(manifest)==len(data['cases'])*2 and complete==total
    seal(OUT/'checks'/f'{stage}-generated.json', dict(inputs_sha256=plan_digest,raw_files=manifest,outputs=total))
if __name__=='__main__':
    run(sys.argv[1])
