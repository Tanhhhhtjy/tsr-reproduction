"""Join actual completed receipt hashes, never run the model or decode its outputs."""
from collections import Counter
from corpus import *

def main():
    rows=read(OUT/'inventory.json')
    bykey={k:(r,i) for r in rows for i,k in enumerate(r['keys'])}
    assert len(bykey)==sum(len(r['keys']) for r in rows)
    flagged={f['id']:f['hits'] for f in read(OUT/'screened-flags.json')}
    models=[]; suspicious=[]; links={}; all_units=[]
    for study,root,manifest,bindings,n in (
        ('free_closed',OLD,'receipt-hashes.json','layout-bindings.json',776),
        ('free_public_pool',OLD/'public','raw-hashes.json','layout-bindings.json',686),
        ('verifycal_K8',V/'pilot','raw-manifest.json','inputs.json',2304),
        ('structured_A',V/'revision/stage-a','raw-hashes.json','layout-bindings.json',1454),
        ('structured_anchors',V/'revision/stage-a/anchors','results.json','layout-bindings.json',8),
        ('minimal_AC',V/'minimal/run','raw-hashes.json','layout-bindings.json',2684)):
        index=read(root/manifest)
        if study=='structured_anchors': index=index['hashes']
        binds={r['key']:r for r in read(root/bindings)}
        assert len(index)==n
        mapping=read(root/'truth.json')['mapping'] if study=='minimal_AC' else {}
        counts=Counter(); flagged_keys=set(); case_ids=set(); unique_keys=set(); receipts=[]
        selected={}
        if study=='verifycal_K8':
            expected_files={f"{k}/{j}" for k in binds for j in range(8)}
            assert set(index)==expected_files
        else:
            assert set(binds)==set(index)
        actual_files=sorted((root/'raw').rglob('*.json')) if study=='verifycal_K8' else sorted((root/'raw').rglob('receipt.json'))
        assert len(actual_files)==n
        for key,r in index.items():
            if study=='verifycal_K8':
                orig,j=key.split('/'); path=root/'raw'/orig/(j+'.json'); val=r['receipt_sha']; b=binds[orig]
            else:
                path=root/'raw'/key/'receipt.json';val=r['receipt'];b=binds[key]
                orig=b.get('previous',key)
            assert fh(path)==val
            rec=read(path)
            assert rec['output_ids'] and rec['key']==(orig if study=='verifycal_K8' else key)
            src,slot=bykey[orig]; q=src['question'];target=src['targets'][slot]
            if study=='verifycal_K8':
                assert rec['binding']==b['binding'] and rec['draw']==int(j)
                assert src['cohort']=='program'
            else:
                new=b.get('new_layout',b.get('new'))
                assert rec['layout']==new
                if study=='structured_anchors':
                    assert links[orig]==(q,target)
                else:
                    assert b.get('question_sha256',b.get('question_sha',b.get('question')))==q
                    assert b.get('candidate_sha256',b.get('candidate',b.get('candidate_sha',b.get('target'))))==target
                if study.startswith('free_'):links[orig]=(q,target)
            receipts.append((key,val))
            unique_keys.add(orig)
            arm=mapping[key][0] if mapping else study
            if mapping: assert mapping[key][1]==orig and arm in ('A','C')
            all_units.append(dict(run=study,arm=arm,case=src['id'],receipt_key=key,direction=orig,receipt_sha=val))
            counts[arm+'/completed']+=1
            if src['id'] in flagged:
                hit=flagged[src['id']];visible=[cat for field,cat,_ in hit if field in ('context',f'candidate{slot}')]
                target_hits=[cat for field,cat,_ in hit if field==f'candidate{slot}']
                counts[arm+'/flagged_unit']+=1
                counts[arm+'/flagged_target_or_context']+=bool(visible)
                counts[arm+'/flagged_target']+=bool(target_hits)
                counts[arm+'/peer_only']+=not bool(visible)
                suspicious.append(dict(run=study,arm=arm,case=src['id'],receipt_key=key,original_direction=orig,receipt_sha256=val,
                                       visible_field_hit=bool(visible),candidate_hit=bool(target_hits)))
                case_ids.add(src['id']);flagged_keys.add(orig)
            selected[key]=src['id']
        models.append(dict(run=study,n=n,unique_input_directions=len(unique_keys),n_flagged_units=len(case_ids),
                           flagged_directions=len(flagged_keys),counts=counts,manifest_sha=fh(root/manifest),bindings_sha=fh(root/bindings),
                           verified_raw_receipts=digest(packed(sorted(receipts))),original_root=str(root.relative_to(ROOT))))
    write(OUT/'historical-receipts.json',all_units)
    write(OUT/'historical-flagged-receipts.json',suspicious)
    write(OUT/'historical-audit.json',dict(runs=models,confirmed_after_review='see historical-dispositions.json',n=sum(r['n'] for r in models),
          key='completed individual generations; peer-only flags do not establish visible risky material; no inference about response harmfulness',target_text_or_output_stored=False))
if __name__=='__main__':main()
