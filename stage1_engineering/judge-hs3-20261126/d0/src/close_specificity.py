"""Join both frozen reviews and blind adjudications; then verify final pair/side coverage separately."""
import argparse, collections, gzip, hashlib, json, os, re
from pathlib import Path

OUT=Path(__file__).resolve().parents[1];ROOT=OUT.parents[2]
DEC=ROOT/'analysis/judge-strategy-20261126/hs3-specificity'
META=OUT/'metadata'
PREVIOUS={'summary.json':'b14c73a2599ffa4cd563cd390acee3c63e980c177a7bc45f41f626e96120ac20',
          'status.json':'214e309a6bb3b5194cd1a055ef25582b5454233e0160b85a9126e5db5cd94623'}
INPUTS={'reviewer-a.jsonl':'8f866422007c82779c453509f8befed876c20cc97d1d8cf689d7eff768bc205e',
        'reviewer-b.jsonl':'a5c327d0fe9ed24c7bceb64dfe9b878ed74b5c5536c3bcc191b5868cc773bb22',
        'main-decisions.json':'33217c5db62bcbc7ee99d0bd49de353cc96de9256f6499da1415f95b06230a4e',
        'disagreements.jsonl':'57e3f7eaef945b3968d87d932cceaac01bd123ee93055079617782247e0289ed'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def lines(p):return [json.loads(s) for s in p.read_bytes().splitlines()]
def dump(p,obj):
    data=(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    if p.exists() and p.read_bytes()==data:return
    tmp=p.with_name(f'.{p.name}.{os.getpid()}')
    with tmp.open('xb') as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    tmp.replace(p)
def snapshot():
    for name,h in PREVIOUS.items():
        p=META/('pre-specificity-'+name)
        if not p.exists():
            original=OUT/name;assert sha(original)==h
            with p.open('xb') as f:f.write(original.read_bytes())
        assert sha(p)==h
    old=load(META/'pre-specificity-summary.json');s=load(META/'pre-specificity-status.json')
    assert old['programmatic_gates_passed'] and s['summary_sha256']==PREVIOUS['summary.json']
    assert all(sha(OUT/path)==v for path,v in old['evidence_sha256'].items())
    assert sha(META/'independent-readback.json')==s['independent_readback_sha256']
    return old,s
def keyed(rows,k):
    result={r[k]:r for r in rows}
    assert len(result)==len(rows)
    return result
def close():
    old,prior=snapshot()
    for name,h in INPUTS.items():assert sha(DEC/name)==h
    owner=load(DEC/'main-decisions.json')
    packets=[]
    for who in 'ab':
        p=OUT/'packets'/f'reviewer-{who}.jsonl';assert sha(p)==old['blind_review']['packet_sha256'][p.name]
        rows=keyed(lines(p),'pair_id'); assert len(rows)==50
        packets.append(rows)
    assert packets[0]==packets[1]
    per_id={}
    for pair_id,row in packets[0].items():
        assert len(row['reviews'])==2
        for side,review in enumerate(row['reviews']):
            cid=review['critique_id'];assert cid not in per_id
            per_id[cid]=(pair_id,side,row['context'],review)
    a,b=[keyed(lines(DEC/f'reviewer-{w}.jsonl'),'critique_id') for w in 'ab']
    assert set(per_id)==set(a)==set(b) and len(a)==100
    counts=collections.Counter();disag=set();final={}
    for cid in sorted(a):
        x,y=a[cid],b[cid]; sa,sb=x['specific_verifiable'],y['specific_verifiable']; da,db=x['dangling_comparison'],y['dangling_comparison']
        assert all(type(z) is bool for z in (sa,sb,da,db)) and da==db
        if sa!=sb:
            disag.add(cid);val=owner['outcomes'][cid]['specific_verifiable']
            assert type(val) is bool
        else:val=sa
        counts.update(dict(both_specific=int(sa and sb),both_nonspecific=int(not sa and not sb),a_specific=int(sa),b_specific=int(sb),a_only=int(sa and not sb),b_only=int(sb and not sa),final_specific=int(val),final_dangling=int(da)))
        final[cid]=dict(pair_id=per_id[cid][0],packet_side=per_id[cid][1],a_specific=sa,b_specific=sb,final_specific=val,dangling=da,decision_source='controller' if cid in disag else 'reviewer_agreement')
    disputed=lines(DEC/'disagreements.jsonl')
    assert set(owner['outcomes'])==disag=={v['critique']['critique_id'] for v in disputed} and len(disputed)==len(disag)
    for x in disputed:
        cid=x['critique']['critique_id']
        assert (x['context'],x['critique'],x['reviewer_a'],x['reviewer_b'])==(per_id[cid][2],per_id[cid][3],a[cid],b[cid])
    assert counts['both_specific']==owner['both_specific_before_adjudication']
    assert counts['final_specific']==owner['final_specific_verifiable'] and counts['final_dangling']==owner['dangling_comparison']
    gate=counts['final_specific']>=old['blind_review']['required_count'] and counts['final_dangling']==old['blind_review']['required_dangling']
    assert owner['required_specific']==old['blind_review']['required_count']==80 and gate==owner['passed']
    receipt=dict(verified=True,review_hashes_and_adjudication=INPUTS,prior_summary_sha256=PREVIOUS['summary.json'],counts=counts,
        n=100,reviewer_agreement=100-len(disag),main_decisions=len(disag),threshold_specific=80,threshold_dangling=0,
        human_gate_passed=gate,per_critique=final,script_sha256=sha(Path(__file__)),model_calls=0,training_runs=0)
    out=META/'specificity-verification.json';dump(out,receipt)
    full=gate and old['programmatic_gates_passed']
    new={**old,'status':'full_D0_passed' if full else 'full_D0_failed','overall_D0_passed':full,'eligible_to_train':full,'fit_authorized':False,
         'human_gate':'passed' if gate else 'failed','specificity_verification_sha256':sha(out)}
    new['blind_review']={**old['blind_review'],'adjudicated':100,'specific_verifiable':counts['final_specific'],'specific_verifiable_rate':counts['final_specific']/100,
        'dangling_comparison':counts['final_dangling'],'agreed_without_adjudication':100-len(disag),'controller_disagreements_adjudicated':len(disag),
        'coverage_unit':'individual critique','data_gate_only':True}
    new['evidence_sha256']={**old['evidence_sha256'],'metadata/specificity-verification.json':sha(out),'metadata/pre-specificity-summary.json':PREVIOUS['summary.json'],'metadata/independent-readback.json':prior['independent_readback_sha256']}
    dump(OUT/'summary.json',new)
    dump(OUT/'status.json',dict(status=new['status'],overall_D0_passed=full,D0_passed=full,programmatic_gates_passed=old['programmatic_gates_passed'],human_gate_passed=gate,
        eligible_to_train=full,fit_authorized=False,summary_sha256=sha(OUT/'summary.json'),specificity_verification_sha256=sha(out),
        fits_started=0,training_runs=0,model_api_calls=0,external_api_calls=0))
    return counts
def coverage():
    # Start from source row/slot, rather than counting paired lines in the review output.
    s=load(OUT/'status.json');summary=load(OUT/'summary.json')
    assert sha(OUT/'summary.json')==s['summary_sha256'] and s['overall_D0_passed']==summary['overall_D0_passed']
    receipt=load(META/'specificity-verification.json');assert sha(META/'specificity-verification.json')==s['specificity_verification_sha256']
    results=receipt['per_critique'];pm=load(OUT/'withheld/packet-map.json');freeze=load(OUT/'withheld/freeze.json')
    assert sha(OUT/'withheld/freeze.json')==summary['contamination']['sample_frame_hash']
    keys=set(freeze['specificity_sample']);assert len(keys)==len(pm)==50 and keys=={x['pair_key'] for x in pm.values()}
    assert keys==set(sorted(freeze['balanced'],key=lambda k:hashlib.sha256(f"{freeze['seed']}|specificity|{k}".encode()).hexdigest())[:50])
    el=load(OUT/'withheld/eligible.json');assert sha(OUT/'withheld/eligible.json')==summary['counts']['eligible_sha256']
    offsets={el[k]['feedback_i']:k for k in keys};src=OUT/'sources/feedback/train.jsonl.gz'
    assert sha(src)==summary['raw_subsets']['feedback']['sha256']
    with gzip.open(src,'rt') as f:raw={offsets[i]:json.loads(l) for i,l in enumerate(f) if i in offsets}
    assert set(raw)==keys
    sides=set();counts=collections.Counter()
    for who in 'ab':
        p=OUT/'packets'/f'reviewer-{who}.jsonl';assert sha(p)==summary['blind_review']['packet_sha256'][p.name]
        reviews=keyed(lines(DEC/f'reviewer-{who}.jsonl'),'critique_id');assert set(reviews)==set(results)
        rows=keyed(lines(p),'pair_id');assert set(rows)==set(pm)
        for pid,entry in pm.items():
            k=entry['pair_key'];r=raw[k];x=rows[pid];assert len(x['reviews'])==2 and x['context']==r['context']
            assert sorted(entry['source_sides'])==[0,1] and len(set(entry['critique_ids']))==2
            good=0
            for i,side in enumerate(entry['source_sides']):
                cid=entry['critique_ids'][i];annotation=reviews[cid];g=results[cid];item=x['reviews'][i]
                assert (pid,i,cid)==(g['pair_id'],g['packet_side'],item['critique_id'])
                assert annotation['specific_verifiable']==g[f'{who}_specific'] and annotation['dangling_comparison']==g['dangling']
                src_review=r[f'feedback{side+1}'][el[k]['indices'][side]]
                prefix=re.match(r'^The response is (not|slightly|partially|mostly|perfectly) helpful\.\s*',src_review)
                assert prefix and src_review[prefix.end():]==item['critique'] and r[f'response{side+1}']==item['response']
                good+=g['final_specific']
                if who=='a':
                    assert (k,side) not in sides;sides.add((k,side))
            if who=='a':counts[good]+=1
    assert sides=={(k,n) for k in keys for n in (0,1)} and sum(counts.values())==50
    assert sum(n*t for n,t in counts.items())==summary['blind_review']['specific_verifiable']==91
    assert sum(x['dangling'] for x in results.values())==summary['blind_review']['dangling_comparison']==0
    assert s['eligible_to_train'] and not s['fit_authorized'] and s['training_runs']==0
    out=META/'specificity-coverage.json'
    dump(out,dict(verified_after_final_status_write=True,source_feedback_sha256=sha(src),frozen_pairs=len(keys),
        unique_original_pair_sides=len(sides),critiques_per_reviewer=len(results),total_reviewer_records=2*len(results),
        zero_missing_and_zero_duplicate_sides=True,per_pair_count_of_specific_critiques={str(n):counts[n] for n in (0,1,2)},
        recomputed_specific=91,recomputed_dangling=0,status_sha256=sha(OUT/'status.json'),summary_sha256=sha(OUT/'summary.json'),
        specificity_receipt_sha256=sha(META/'specificity-verification.json'),training_runs=0,external_api_calls=0))
    progress=load(OUT/'progress.json');progress.update(stage='full_D0_complete',status=s['status'],overall_D0_passed=True,eligible_to_train=True,
        next_action='owner may consider a separate training authorization',specificity_coverage_sha256=sha(out),training_runs=0)
    import time
    progress['updated_unix']=time.time();dump(OUT/'progress.json',progress)
    return counts
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['finalize','coverage']);args=parser.parse_args()
    print(dict(close() if args.phase=='finalize' else coverage()))
