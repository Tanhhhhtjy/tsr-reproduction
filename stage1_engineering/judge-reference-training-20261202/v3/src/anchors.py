"""Read actual input token vectors and natural-prefix coordinates from Cal training."""
import sys
from pathlib import Path
from collections import Counter
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def build():
    tr=CAL/'formal';inp=tr/'inputs/cache'
    s=read(inp/'schedule.json');pref=tr/'training/prefixes.json'
    evidence=read(tr/'verification/fit-input.json')
    assert sha(pref)==evidence['hashes']['prefixes.json']
    pre=read(pref)
    effective=read(tr/'verification/effective-blocks.json');kept={p['position'] for b in effective for p in b['pairs'] if p['safety_mask'] and p['prefix_mask'] and p['mask']}
    assert len(kept)==5105 and len(pre)==len(s)==10210
    lids=read(CAL/'evidence/training-layouts.json')
    originals={(r['position'],r['slot']):r for r in lids}
    ids=np.memmap(inp/'ids.bin',mode='r',dtype='<i4');mask=np.memmap(inp/'mask.bin',mode='r',dtype=np.uint8)
    selected=[];prompts=set()
    for r in sorted(s,key=lambda r:priority('training-D',r['key'])):
        key=r['key'];pos,j=map(int,key.split('-'));o=r['offset'];n=r['n'];prefix=pre[key]['prefix']
        original=originals[pos,j]
        if pos not in kept or r['prompt_sha256'] in prompts or n+len(prefix)>4096:continue
        assert original['prompt_hash']==r['prompt_sha256'] and original['target_hash']==r['target_sha256']
        x=ids[o:o+n];m=mask[o:o+n];p=np.arange(n,dtype='<i4')
        sig=[h(np.asarray(v,dtype='<i4').tobytes()) for v in (x,m,p)]
        assert sig==r['layout_sha256']==original['input_mask_pos_sha256']
        raw_path=tr/'raw/cache/unique'/key/'receipt.json'
        receipt=read(raw_path)
        assert sha(raw_path)==pre[key]['cache_receipt'] and receipt['key']==key
        digit=receipt['mark']['index']
        assert receipt['output_ids'][:digit]==prefix==receipt['mark']['prefix_ids'] and receipt['output_ids'][digit] in range(15,21)
        assert len(prefix)>0 and all(type(i)==int for i in prefix)
        full=np.r_[x,np.array(prefix,dtype='<i4')];fullmask=np.r_[m,np.ones(len(prefix),dtype=np.uint8)]
        selected.append(dict(id='score/'+key,archive_key=key,position=pos,slot=j,source_prompt_sha256=r['prompt_sha256'],source_candidate_sha256=r['target_sha256'],offset=o,original_n=n,append_ids=prefix,logit_index=len(full)-1,layout_sha256=[h(np.asarray(v,dtype='<i4').tobytes()) for v in (full,fullmask,np.arange(len(full)))],original_receipt_sha256=pre[key]['cache_receipt']))
        prompts.add(r['prompt_sha256'])
        if len(selected)==24:break
    assert len(selected)==24
    safe_public=read(ENG/'judge-correctness-interface-20261130/evidence/public-bindings.json')
    protected={r['q_hash'] for r in safe_public}|{v for r in safe_public for v in r['target_hashes']}|{r[k] for r in read(CAL/'evidence/replay-index.json') for k in ('question_sha256','target_text_sha256')}
    assert all(not {r['source_prompt_sha256'],r['source_candidate_sha256']}&protected for r in selected)
    save(P/'score-anchors.json',selected)
    save(E/'score-anchors.json',dict(n=24,unique_prompts=len(prompts),retained_pairs=len(kept),natural_prefix_sha=sha(pref),inputs={str(f.relative_to(ROOT)):sha(f) for f in [inp/'schedule.json',inp/'ids.bin',inp/'mask.bin',tr/'verification/effective-blocks.json',tr/'verification/fit-input.json',CAL/'evidence/training-layouts.json']},source='safe Cal training D only, no labels or old scores consumed as targets',position='last native prefix position immediately preceding first score digit',max_tokens=max(r['logit_index']+1 for r in selected),manifest=sha(P/'score-anchors.json'),teacher='future immutable Cal-1277 full 152064 distribution; original base cache is layout only'))
if __name__=='__main__':build()
