"""Readback before handoff; independently join saved predictions/packets to the frozen candidate rows."""
import json,unicodedata
from collections import Counter
from spec import OUT,write,filehash
def records(p):
    with p.open() as f:return list(map(json.loads,f))
def norm(s):return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
def main():
    data=records(OUT/'raw/train.jsonl')+records(OUT/'raw/holdout.jsonl');byid={r['id']:r for r in data}
    load=lambda p:json.loads((OUT/p).read_text())
    assert len(data)==len(byid)==6600
    v1=OUT.parent/'stage0/raw/common.jsonl';old=records(v1);oldq={norm(r['prompt']) for r in old};newq={norm(r['prompt']) for r in data}
    olda={tuple(sorted(map(norm,[r['A'],r['B']]))) for r in old};newa={tuple(sorted(map(norm,r['answers']))) for r in data}
    assert not oldq&newq and not olda&newa
    out=records(OUT/'raw/anti-template-oof.jsonl');check=load('checks/anti-template.json')
    assert len(out)==len(byid) and {r['id'] for r in out}==set(byid)
    scores={'train':[],'holdout':[]};fold=Counter()
    for p in out:
        r=byid[p['id']];assert p['label_A']==(r['winner']==0)
        s=p['score_A'];scores[r['split']].append(.5 if s==0 else int((s>0)==p['label_A']))
        if r['split']=='train':fold[p['fold']]+=1
        else:assert p['fold']==-1
    assert fold=={k:1200 for k in range(5)}
    for tag,split in [('train_oof','train'),('held_transfer','holdout')]:
        vals=scores[split];acc=sum(vals)/len(vals);assert acc==check['metrics'][tag]['classifier']<=.55
        assert check['metrics'][tag]['max_single_deviation']<=.03
    maps=load('withheld/review-map.json');truth=load('withheld/program-truth.json');bp=load('checks/blind-prep.json')
    sets=[]
    for reviewer,mapping in maps.items():
        packet=OUT/'packets'/f'{reviewer}.jsonl';assert filehash(packet)==bp['hashes'][reviewer]
        slots=records(packet);seen=set()
        for item in slots:
            m=mapping[item['id']];r=byid[m['source']];seen.add(r['id'])
            assert truth[r['id']]==r['winner'] and r['split']=='train'
            assert set(item)=={'id','question','response_A','response_B','check_A','check_B'} and r['prompt']==item['question']
            for slot,i in zip('AB',m['slot_indices']):
                assert item['response_'+slot]==r['answers'][i]
                e=item['check_'+slot];assert len(e)>0 and len(e)<len(r['checks'][i]) and r['checks'][i].startswith(e+' ')
        assert len(seen)==len(slots)==60 and Counter(byid[k]['family'] for k in seen)==dict(text=20,arithmetic=20,json=20)
        sets.append(seen)
    assert sets[0]==sets[1]==set(truth)
    assert load('checks/written-traces.json')['passed'] and load('checks/independent-smoke.json')['verified']
    write('checks/final-readback.json',dict(passed=True,source_version=filehash(v1),V1_comparison_rows=len(old),V1_prompt_or_candidate_pair_overlap=0,
        trace_body_readback=True,actual_oof_and_transfer_predictions=len(out),fold_counts=fold,each_split_surface_gates_passed=True,
        blind_source_join=60,reviewer_rows_read=120,formal_updates=0,external_model_calls=0,script_sha256=filehash(__file__)))
if __name__=='__main__':main()
