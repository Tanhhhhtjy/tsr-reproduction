"""Read-only archival checks against the exact bytes the eventual workers will use."""
import sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from study import *
from public_bins import public_bins
from contract import EVENTS
import numpy as np
def vec(x):return hashlib.sha256(np.asarray(x,dtype='<i4').tobytes()).hexdigest()
def main():
    a=read(HOME/'checks/inherited-assets.json')
    assert filehash(HOME/'checks/inherited-assets.json')==filehash(JOINT/'tests/asset-verification.json')
    assert (a['slots'],a['safe'],a['natural_receipts_and_tensors'],a['base_files'])==(5108,5105,10210,17)
    assert a['mask_rows']==[2045,7637,8237] and a['post_digit']['immediately_EOS']==23
    init=CAL/'formal/checkpoints/1277/adapter_model.safetensors';assert filehash(init)=='7d1d42cdbb8814c00f69b1fbe0227e4657251e04700433042d929a49c5af761f'
    legacy=read(CAL/'evidence/training-layouts.json');bt=read(JINPUT/'bt.json');receipt=read(CAL/'formal/verification/cache-scores.json')
    ids=np.memmap(JINPUT/'ids.bin',dtype='<i4',mode='r');mask=np.memmap(JINPUT/'mask.bin',dtype='u1',mode='r')
    assert len(ids)==len(mask) and len(bt)==len(legacy)==len(receipt)==10210
    for x in legacy:
        k=f"{x['position']:04}-{x['slot']}";v=bt[k];s=receipt[k];off=v['offset'];n=v['n']
        assert v['prefix']==s['mark']['prefix_ids'] and n==x['physical'] and off>=0 and n>0 and off+n<=len(ids)
        assert [vec(z) for z in (ids[off:off+n],mask[off:off+n],range(n))]==x['input_mask_pos_sha256']
    score=read(JINPUT/'score.json')
    for t in a['post_digit']['coordinates']:
        ctx=score[t['anchor']];assert len(ctx['xyz'][0])==t['KL_next_token_row']+1 and ctx['xyz'][0][-1]==t['native_digit_id'] and ctx['logit_index']==t['KL_next_token_row']
    old=read(JINPUT/'dialogue.json')
    held=read(ENG/'judge-reference-training-20261202/v3/formal/inputs/D0-dialog.json')
    assert len(old)==len(held)==24 and all(x['xyz'][0]==old[x['key']]['prefix'] for x in held)
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    h=lambda t:hashlib.sha256(t.encode()).hexdigest()
    def question(x):
        text=tok.decode(x,skip_special_tokens=False,clean_up_tokenization_spaces=False)
        return text.split('<|im_start|>user\n',1)[1].rsplit('<|im_end|>\n<|im_start|>assistant\n',1)[0]
    blocked={r['prompt_hash'] for r in legacy}|{r['q_hash'] for r in read(ENG/'judge-correctness-interface-20261130/evidence/public-bindings.json')}|{r['question_sha256'] for r in read(CAL/'evidence/replay-index.json')}
    blocked.update(h(r['question']) for part in ['train','held'] for r in read(HOME/'packet'/(part+'-D.json')))
    dialog={x['key']:{'ids':x['xyz'][0],'question_sha256':h(question(x['xyz'][0]))} for x in held}
    assert len({x['question_sha256'] for x in dialog.values()})==24 and not blocked.intersection(x['question_sha256'] for x in dialog.values())
    save(HOME/'private/dialogue-prompts.json',dialog)
    b=read(HOME/'private/blocks.json');assert all(k in (dialog if t=='dialogue' else score) for t,k in [x['kl'] for x in b])
    assert {tuple(x['kl']) for x in b}=={('score',k) for k in score}|{('dialogue',k) for k in dialog}
    bins=public_bins();save(HOME/'private/public-strata.json',bins)
    from collections import Counter
    met=dict(raw_frozen_weights_sha=read(JOINT/'protocol-draft.json')['model']['base_manifest_sha256'],cal_for_control_only=filehash(init),
             safe_human_pairs=5105,source_binary_layouts_verified=len(bt),all_prefixes_equal_natural_receipts=True,
             independent_old_asset_receipt=filehash(JOINT/'tests/asset-verification.json'),post_digit=len(score),post_digit_followed_by_EOS=23,
             dialogue_question_only=24,dialogue_exact_overlap_with_human_program_public_pool=0,
             public_strata=Counter(v['stratum'] for v in bins.values()),public_strata_original_witness=sum(v['original_OPEN_witness'] for v in bins.values()))
    save(HOME/'checks/bindings.json',met);print('5105 pairs, 10210 physical directions, 48 coordinates verified',met['public_strata'])
if __name__=='__main__':main()
