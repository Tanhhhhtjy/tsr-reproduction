"""Freeze the locked selector before inspecting any external receipts; CPU and tokenizer only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import (A, B, FULL, FULL_SHA, HOLD, HOLD_SHA, LC, MODEL, POST, PROTOCOL, S1,
                    ARMS, Fraction, aligned, blind, check, digest, exact_mean, j1, pins,
                    read, rel, save, sha_text, winner)

def main():
    import transformers
    lock = pins()
    lam = Fraction(lock['lambda_exact'])
    hashes = {}
    def record(path, expected=None):
        value = digest(path)
        check(expected is None or value == expected, f'input hash {path}')
        hashes[rel(path)] = value
        return value
    for path in [PROTOCOL,A/'lambda.json',A/'verification.json',A/'code-hashes.json',
                 POST/'prepare-phase2.json',POST/'raw-j1/provenance.json',LC/'holdout-pin.json',LC/'j1/provenance.json']:
        record(path)
    check(digest(A/'code-hashes.json') == lock['evidence_sha256']['code-hashes.json'], 'Stage-A sources manifest')
    for name in ('stage_a.py','calibrate.py'):
        record(A/'src'/name,read(A/'code-hashes.json')['sha256'][name])
    prep=read(POST/'prepare-phase2.json')
    prov=read(POST/'raw-j1/provenance.json')
    prior=read(LC/'j1/provenance.json')
    check(prep['lineage_reverified'] and prov['full_rows_sha256']==prep['full_rows_sha256']==FULL_SHA
          and prov['holdout_sha256']==prep['holdout_sha256']==read(LC/'holdout-pin.json')==HOLD_SHA,
          'phase2 input pins')
    record(HOLD,HOLD_SHA)
    record(FULL,FULL_SHA)
    h, full=read(HOLD),read(FULL)
    check(full['holdout_sha256']==HOLD_SHA and full['d2_sha256']==h['d2_sha256'] and
          prior['pin']==HOLD_SHA and prov['run_id']==prior['run_id']==lock['run_id']==full['run_id']==h['run_id'],
          'full pool source/run')
    record(POST/'phase2-spec.json',prov['phase2_spec_sha256'])
    check(prov['phase2_spec_sha256']==prep['phase2_spec_sha256'], 'source spec')
    record(POST/'raw_j1.py',prov['readout_source'])
    record(S1/'j1.py',prov['j1_source'])
    record(LC/'src/readout.py',prior['readout_source'])
    record(j1.UP,prior['rubric_source'])
    record(MODEL/'.done.json',h['m1_manifest'])
    manifest=read(MODEL/'.done.json')
    check(manifest['run_id']==h['run_id'] and prior['m1_manifest']==h['m1_manifest']
          and prior['weights']==prov['weights'] and prior['j1_source']==prov['j1_source'], 'M1 score provenance')
    for name,sha in prov['weights'].items():
        check(manifest['files'][name]==sha,'M1 manifest '+name)
        if not name.endswith('.safetensors'):
            record(MODEL/name,sha)
    tokenizer=transformers.AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    ids=h['holdout']
    check(len(ids)==len(set(ids))==prep['rows']==300 and
          [r['row'] for r in h['rows']]==[r['row'] for r in full['rows']]==ids, 'frozen row sequence')
    check(len({r['prompt'].strip() for r in full['rows']})==len(ids),'duplicate prompt')
    rows=[]
    for row,old in zip(full['rows'],h['rows']):
        rid=row['row']
        p=POST/'raw-j1'/f'{rid}.json'
        q=LC/'j1'/f'{rid}.json'
        score_hash, bounded_hash=record(p),record(q)
        raw,lc=read(p),read(q)
        slots=aligned(row,raw,HOLD_SHA)
        cs, entries=row['candidates'],raw['entries']
        limited=[i for i,s in enumerate(slots) if s.excess==0]
        check(all(row[k]==old[k] for k in ('row','prompt','rejected','default')) and
              len(cs)==old['n_original'] and [cs[i] for i in limited]==old['candidates'] and
              lc['row']==rid and lc['pin']==HOLD_SHA and lc['near']==old['near'] and lc['default']==old['default']
              and [entries[i] for i in limited]==lc['entries'], f'bounded archive row {rid}')
        hard=max(limited,key=lambda i:slots[i].score)
        check(lc['j1']==raw['limited_j1']==slots[hard].name and
              raw['new_forwards']==len(cs)-len(limited) and raw['raw_winner_outside_bounded']==(lc['j1']!=raw['j1']),
              f'bounded winner {rid}')
        for c,e in zip(cs,entries):
            prompt=j1.prompt_text(tokenizer,row['prompt'],c['text'])
            check(blind.valid_readout(e) and sha_text(prompt)==e['prompt_sha256'] and
                  e['n_tokens']==len(tokenizer.encode(prompt,add_special_tokens=True)), f'J1 prompt/readout {rid}/{c["id"]}')
        ix=winner(slots,lam)
        indices=dict(default=0,raw_j1=[s.name for s in slots].index(raw['j1']),j1_lc=hard)
        rows.append(dict(row=rid,prompt_sha256=sha_text(row['prompt']),raw_j1_sha256=score_hash,
                         bounded_scores_sha256=bounded_hash,sp=ix,opponents=indices,
                         random_expected_length=str(exact_mean([s.length for s in slots])),
                         slots=[dict(id=s.name,length=s.length,text_sha256=sha_text(c['text']),
                                     stripped_sha256=sha_text(c['text'].strip()),score_hex=float(s.score).hex(),
                                     j1_prompt_sha256=e['prompt_sha256']) for s,c,e in zip(slots,cs,entries)]))
    check(sum(len(r['slots']) for r in rows)==prep['full_legal_slots'], 'slot count')
    save(B/'selection-inputs.json',hashes)
    save(B/'selections.json',dict(rows=rows,inputs_sha256=digest(B/'selection-inputs.json'),
                                  lambda_exact=str(lam),holdout_sha256=HOLD_SHA,full_rows_sha256=FULL_SHA))
    def length(r):
        return r['slots'][r['sp']]['length']
    def different(r,arm,field=None):
        i,j=r['sp'],r['opponents'][arm]
        return i!=j if field is None else r['slots'][i][field]!=r['slots'][j][field]
    changes={a:dict(slot=sum(different(r,a) for r in rows),
                    text=sum(different(r,a,'stripped_sha256') for r in rows)) for a in ARMS}
    avg=exact_mean([length(r) for r in rows])
    base=exact_mean([r['slots'][0]['length'] for r in rows])
    rand=exact_mean([r['random_expected_length'] for r in rows])
    metrics=dict(rows=len(rows),slots=sum(len(r['slots']) for r in rows),mean_sp=avg,mean_default=base,
                 mean_random=rand,delta_default=avg-base,delta_random=avg-rand,
                 delta_default_decimal=float(avg-base),delta_random_decimal=float(avg-rand),
                 changed_vs=changes,neither_raw_nor_lc_slot=sum(different(r,'raw_j1') and different(r,'j1_lc') for r in rows),
                 selections_sha256=digest(B/'selections.json'))
    save(B/'lengths.json',metrics)
    print((B/'lengths.json').read_text().strip(),flush=True)

if __name__=='__main__':
    main()
