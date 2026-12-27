import gzip,sys,collections,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import *
from labels import ALL,FIELDS,target,encoded,SYSTEM
from common import MODEL,CAP,read_rows
from layout import band
from runtime import digest,messages
from transformers import AutoTokenizer

def main():
    isolate();progress('checking training labels and replay provenance')
    hist=load(B/'audit.json');files={DATA/k:v for k,v in hist['supporting_files'].items() if k!='validation.jsonl.gz'}
    refs=[DEC,B/'schedule.json',B/'index.json',B/'config.json',B/'model-integrity.json',OLD/'cache-verification.json',
          W/'preflight/static.json',W/'preflight/gpu.json',W/'formal/src/fit.py',OLD/'src/runtime.py',B/'src/common.py',W/'src/layout.py',
          W/'formal/runs/L/fit-verification.json',PREV/'summary.json',REBUILD/'environment-receipt.json',REBUILD/'env-spec.json']
    for p,h in files.items():pin(p,h)
    model=load(B/'model-integrity.json')
    for f,h in model['verified'].items():pin(Path(model['path'])/f,h)
    files.update({p:sha(p) for p in refs});pin(PREV/'summary.json',load(PREV/'status.json')['summary_sha256'])
    seal(OUT/'inputs/sources.json',dict(pins={str(p):h for p,h in files.items()},base=model,prior_gpu_hours=load(PREV/'summary.json')['cumulative_gpu_hours'],
         seed=20261123,scope='all scheduled training pairs and natural replay cache only',template=SYSTEM,template_sha256=key(SYSTEM),
         numerical_policy=load(OUT/'inputs/numerics.json')))
    scores=collections.defaultdict(list)
    with gzip.open(DATA/'train.jsonl.gz','rt') as f:
        for i,l in enumerate(f):
            r=json.loads(l);scores[(r['prompt'],r['response'])].append((i,{k:r[k] for k in ALL}))
    tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True);rows=read_rows()
    schedule=load(B/'schedule.json')['train_pair_order'];idx={r['row']:r for r in load(B/'index.json')}
    assert len(schedule)==len(set(schedule))==5108
    pool=[i for i,r in idx.items() if r['role']=='judge' and r['split']=='train'];assert set(pool)==set(schedule)
    weights=load(W/'preflight/static.json')['weights'];bins=collections.Counter();token_counts=collections.Counter();sides=collections.Counter();codes=collections.Counter();records=[]
    for seq,i in enumerate(schedule):
        r=rows[i];assert r['split']=='train' and r['preference_strength']!=0
        curr=[scores[r['prompt'],r[f'response_{j}']] for j in (1,2)];assert all(len(x)==1 for x in curr)
        (i1,s1),(i2,s2)=[x[0] for x in curr]
        assert all(type(v) is int and 0<=v<=4 for e in (s1,s2) for v in e.values())
        win='A' if r['preference_strength']<0 else 'B';z=band(r);bins[z]+=1
        assert idx[i]['winner']==('AB'.index(win)+1);views=[]
        for flip in (False,True):
            t=target(s2,s1,'B' if win=='A' else 'A') if flip else target(s1,s2,win)
            prefix,full=encoded(tok,r,flip,t)
            assert len(full)<=CAP and full[-1]==tok.eos_token_id and len(full)-len(prefix)<=32
            token_counts[len(full)-len(prefix)]+=1
            views.append(dict(flip=flip,target=t,target_ids=full[len(prefix):],prefix_ids_sha256=digest(prefix),tokens=len(full),answer_id=full[-2]))
        s=''.join(l[-1] for l in views[0]['target'].splitlines());fl=''.join(l[-1] for l in views[1]['target'].splitlines())
        assert fl==s.translate(str.maketrans('AB=','BA='))
        codes[s]+=1
        for n,v in zip((*FIELDS,'answer'),s):sides[n,v]+=1
        records.append(dict(row=i,schedule_position=seq,score_rows=[i1,i2],prompt_sha256=key(r['prompt']),
          response_sha256=[key(r['response_1']),key(r['response_2'])],scores=[s1,s2],preference_strength=r['preference_strength'],band=z,L_weight=weights[z],views=views))
    seal(OUT/'inputs/pairs.json',records)
    assert dict(bins)==load(W/'preflight/static.json')['counts']['train']['counts']
    cv=load(OLD/'cache-verification.json');assert cv['passed'] and len(cv['receipt_sha256_by_position'])==1277
    natural=cv['natural_positions_in_order'];replay=[];invalid=collections.Counter()
    for pos,h in enumerate(cv['receipt_sha256_by_position']):
        p=OLD/'replay'/f'{pos:04}.json';pin(p,h);r=load(p)
        if r['status']!='natural_stop':
            invalid[r['status']]+=1;continue
        ids=messages(tok,rows[r['row']],'replay');ans=r['answer_ids']
        assert idx[r['row']]['split']=='train' and idx[r['row']]['role']=='replay_pool'
        assert digest(ids)==r['prefix_ids_sha256'] and digest(ans)==r['answer_ids_sha256']
        assert len(ans)>1 and ans[-1]==tok.eos_token_id and tok.eos_token_id not in ans[:-1] and len(ids)+len(ans)<=CAP
        replay.append(dict(position=pos,row=r['row'],prefix_tokens=len(ids),answer_tokens=len(ans),receipt_sha256=h))
    assert [r['position'] for r in replay]==natural and len(replay)==1191 and len(set(natural))==1191
    seal(OUT/'inputs/replay.json',dict(natural=replay,block_positions=[natural[k%len(natural)] for k in range(1277)],excluded=dict(invalid)))
    seal(OUT/'checks/data.json',dict(passed=True,pairs=len(records),present_sides=2*len(records),unique_exact_source_matches=2*len(records),
      dimensions=list(ALL),supervised_attribute_lines=list(FIELDS),complexity='audited only',counts_by_band=dict(bins),L_weights=weights,
      token_counts_including_EOS=dict(token_counts),max_sequence=max(v['tokens'] for r in records for v in r['views']),label_counts={n:{s:sides[n,s] for s in 'AB='} for n in (*FIELDS,'answer')},
      mirror_checks=len(records),distinct_target_patterns=len(codes),natural_replays=len(natural),cycle_wraps=1277-len(natural),
      max_replay_tokens=max(r['answer_tokens'] for r in replay),max_replay_total=max(r['prefix_tokens']+r['answer_tokens'] for r in replay),
      pairs_sha256=sha(OUT/'inputs/pairs.json'),replay_sha256=sha(OUT/'inputs/replay.json'),input_sha256=sha(OUT/'inputs/sources.json')))
if __name__=='__main__':main()
