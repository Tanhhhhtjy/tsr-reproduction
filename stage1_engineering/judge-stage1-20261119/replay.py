"""Reconstruct the official D2 and freeze the common holdout before inference."""
import argparse
import ast
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import tempfile
from assets import HERE, RUN, SNAP, SOURCE, DEV_DATA, NAMES, QA_HASH, DIAG, dev_ids, qa_rows, sha

sys.dont_write_bytecode = True
for filename in ('score_validation.py','length_pairing.py','build_pairs.py'):
    if sha(SNAP/filename) != SOURCE['src/'+filename]:
        raise RuntimeError('executed-source mismatch: '+filename)
sys.path.insert(0,str(SNAP))
from score_validation import remove_invalid_candidates
from length_pairing import select_first_distinct_pair

SEED = 20261119
STATS = json.loads((RUN/'pair_statistics/iter1_future_tie_charcap_distinct/D2/stats.json').read_text())
# Use the field order in build_pairs.py:136-138,193 (also needed for the archived byte hash).
SYS = next(ast.literal_eval(node.value) for node in ast.parse((SNAP/'build_pairs.py').read_text()).body
           if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SYS' for t in node.targets))

def write_once(path, data):
    """Publish complete JSON, or verify an identical existing result on restart."""
    path=Path(path)
    if not path.resolve().is_relative_to(HERE):
        raise ValueError('output outside phase directory')
    path.parent.mkdir(parents=True,exist_ok=True)
    blob=(json.dumps(data,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n').encode()
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(blob); f.flush(); os.fsync(f.fileno())
            try:
                os.link(tmp,path)
            except FileExistsError:
                if path.read_bytes()!=blob:
                    raise ValueError(f'existing artifact differs: {path}')
        finally:
            tmp.unlink(missing_ok=True)

def legal_row(i,prompt,current,past,future):
    for raw in (current,past,future):
        if raw['prompt'] != prompt:
            raise ValueError(f'qa2 row mismatch at row {i}')
    c,r,f=map(remove_invalid_candidates,(current,past,future))
    pair=select_first_distinct_pair(c,r,f,max_chosen_characters=2500)
    if not pair['valid']:
        return None  # do not rescue a prompt dropped by the source-priority rule
    rejected=pair['rejected']['text']
    entries=[]
    for label,raw in [('Mf1',f),('M1',c)]:
        for idx,txt,s in zip(raw['original_candidate_indices'],raw['responses'],raw['scores']):
            if s==pair['chosen_score'] and len(txt)<=2500 and txt.strip()!=rejected.strip():
                entries.append(dict(id=f'{label}/{idx}',text=txt))
    if not entries or entries[0]['text']!=pair['chosen']['text']:
        raise ValueError(f'official Default diverged at {i}')
    return dict(row=i,prompt=prompt,rejected=rejected,default=entries[0]['id'],candidates=entries)

def canonical_row(row):
    def chat(text):
        return [SYS,{'content':row['prompt'],'role':'user'},{'content':text,'role':'assistant'}]
    return {'prompt':row['prompt'],'chosen':chat(row['candidates'][0]['text']),'rejected':chat(row['rejected'])}

def load_pools(path, original):
    expected={Path(x['path']).name:x['sha256'] for x in json.loads((RUN/'training_metrics/iter1-consumed-caches.json').read_text())}
    raw=[]; hashes={}
    for name in NAMES:
        p=path/f'1_{name}_judgement.json'; h=sha(p); hashes[name]=h
        if original and h!=expected[p.name]:
            raise ValueError('original PR #1 cache digest mismatch: '+p.name)
        data=json.loads(p.read_bytes())
        if len(data)!=5000 or any(len(d['responses'])!=7 for d in data):
            raise ValueError('expected 5,000 aligned rows x 7: '+str(p))
        raw.append(data)
    return raw,hashes

def frame_ids(rows,prompts,dev):
    blocked_text={prompts[i] for i in dev}
    return sorted(r['row'] for r in rows if len(r['candidates'])>=2 and r['row'] not in dev and r['prompt'] not in blocked_text)

REBUILT = 'PR1-protocol-rebuild-v1'
def rebuilt_receipt(trial):
    if trial.resolve() != (HERE/'rebuild/run').resolve():
        raise ValueError('unexpected rebuild location')
    run_id=(HERE/'rebuild/run-id.txt').read_text().strip()
    completed=json.loads((trial/'complete.json').read_bytes())
    if completed['run_id']!=run_id or completed['models']!=['M0','Mf0','M1','Mf1']:
        raise ValueError('incomplete four-model reconstruction')
    d2=trial/'data/iter1_future_tie_charcap_distinct/D2'
    pair=json.loads((d2/'complete.json').read_bytes())
    stats=json.loads((d2/'stats.json').read_bytes())
    if (pair['rows']!=stats['n_pairs'] or pair['sha256']!=sha(d2/'train.json') or
        not stats['strict_score_gap'] or stats['max_chosen_characters']!=2500 or not stats['require_distinct_text']):
        raise ValueError('D2 does not match the completed rebuild')
    hashes={}
    for name,stage in zip(NAMES,('iter1-current','iter1-current','iter1-future-judge')):
        receipt=json.loads((trial/'logs'/(stage+'.merged.json')).read_bytes())
        path=trial/'data/iter1'/f'1_{name}_judgement.json'
        hashes[name]=receipt['files'][str(path.resolve())]
    m1=trial/'models/M1/.done.json'
    if json.loads(m1.read_bytes())['run_id']!=run_id:
        raise ValueError('M1 run ID mismatch')
    return dict(run_id=run_id,pools=hashes,d2=pair['sha256'],n=pair['rows'],m1_manifest=sha(m1))

def freeze(trial, resampled=False, rebuilt=False):
    trial=Path(trial)
    if rebuilt and resampled:raise ValueError('ambiguous provenance')
    if resampled and trial.resolve()!=(HERE/'regen').resolve():
        raise ValueError('resample must use separately registered inference-only output')
    reg=rebuilt_receipt(trial) if rebuilt else {}
    raw,hashes=load_pools(trial/'data/iter1',not (resampled or rebuilt))
    if rebuilt and reg['pools']!=hashes:raise ValueError('rebuilt inference output digest mismatch')
    if resampled:
        reg=json.loads((trial/'digests.json').read_text())
        if reg['pools']!=hashes or reg['bindings']!=sha(trial/'bindings.json'):
            raise ValueError('resample lineage mismatch')
    prompts=qa_rows(); rows={}
    h=hashlib.sha256()
    for i,p in enumerate(prompts):
        row=legal_row(i,p,*(group[i] for group in raw))
        if row:
            rows[i]=row
            h.update((json.dumps(canonical_row(row),ensure_ascii=False)+'\n').encode())
    expected=reg['d2'] if (resampled or rebuilt) else STATS['train_json_sha256']
    if h.hexdigest()!=expected or (rebuilt and len(rows)!=reg['n']) or (not (resampled or rebuilt) and len(rows)!=4160):
        raise ValueError('fixed rejected / retained / original-order D2 byte verification failed')
    stored=trial/'data/iter1_future_tie_charcap_distinct/D2/train.json'
    if stored.exists() and sha(stored)!=h.hexdigest():
        raise ValueError('stored D2 conflicts with original manifest')
    dev=set.union(*dev_ids())
    dev_text={prompts[i] for i in dev}
    if sum(p in dev_text for p in prompts)!=574:raise ValueError('unexpected development exclusions')
    frame=frame_ids(rows.values(),prompts,dev)
    rng=random.Random(SEED)
    ids=sorted(rng.sample(frame,300)); ref=sorted(rng.sample(ids,100))
    return dict(**({'rebuild':reg} if rebuilt else {}),
                version=REBUILT if rebuilt else 'PR1-inference-resample-v1' if resampled else 'PR1-original',qa_sha256=QA_HASH,cache_hashes=hashes,
                d2_sha256=h.hexdigest(),seed=SEED,n_retained=len(rows),n_frame=len(frame),
                excluded_dev_rows=sorted(dev),excluded_with_text=sorted(i for i,p in enumerate(prompts) if p in dev_text),
                legal_count_histogram=dict(Counter(len(x['candidates']) for x in rows.values())),
                reference=ref,holdout=ids,rows=[rows[i] for i in ids])

def dev_sample():
    groups,_=load_pools(DEV_DATA,False)
    questions=qa_rows(); dev,_=dev_ids(); selected=[]
    for i in sorted(dev):
        row=legal_row(i,questions[i],*(g[i] for g in groups))
        if row and len(row['candidates'])>=2:
            selected.append(row)
        if len(selected)==2:
            return selected
    raise ValueError('two usable dev rows unavailable')

def load_frozen():
    path=HERE/'formal/holdout.json'
    d=json.loads(path.read_bytes())
    pin=json.loads((HERE/'formal/holdout-pin.json').read_bytes())
    if pin!=sha(path) :
        raise ValueError('holdout verification failed')
    if d['version']=='PR1-original':
        expected=STATS['train_json_sha256']
    elif d['version']=='PR1-inference-resample-v1':
        receipt=json.loads((HERE/'regen/digests.json').read_text())
        if d['cache_hashes']!=receipt['pools']: raise ValueError('invalid resample binding')
        expected=receipt['d2']
    elif d['version']==REBUILT:
        receipt=rebuilt_receipt(HERE/'rebuild/run')
        if d['rebuild']!=receipt or d['cache_hashes']!=receipt['pools'] or d['n_retained']!=receipt['n']:
            raise ValueError('frozen holdout does not match rebuilt run')
        expected=receipt['d2']
    else: raise ValueError('unknown pool version')
    if d['d2_sha256']!=expected:raise ValueError('fixed rejected verification failed')
    ids=d['holdout']; ref=d['reference']; rows=d['rows']
    if len(set(ids))!=300 or len(set(ref))!=100 or not set(ref)<=set(ids) or ids!=[r['row'] for r in rows]:
        raise ValueError('invalid sample membership')
    prompts=qa_rows()
    if frame_ids(rows,prompts,set.union(*dev_ids()))!=sorted(ids) or any(r['prompt']!=prompts[r['row']] for r in rows):
        raise ValueError('holdout overlaps development or is misaligned')
    return d,pin

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trial',type=Path,help='read-only PR #1 trial root (exact cache digests required)')
    parser.add_argument('--resampled',action='store_true',help='use separately hashed inference-only pool')
    parser.add_argument('--rebuilt',action='store_true',help='verify and replay the completed four-model protocol reconstruction')
    a=parser.parse_args()
    result=freeze(a.trial,a.resampled,a.rebuilt)
    path=HERE/'formal/holdout.json'
    write_once(path,result); write_once(path.with_name('holdout-pin.json'),sha(path))
    print('holdout',sha(path),'eligible',result['n_frame'],'retained',result['n_retained'])
