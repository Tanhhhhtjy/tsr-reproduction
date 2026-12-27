"""Read-only byte and provenance checks. No model or network code."""
from array import array
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path
import gzip, hashlib, json, sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ENG = ROOT / 'engineering'
CAL = ENG / 'judge-qwen-cal-20261130'
V3 = ENG / 'judge-reference-training-20261202/v3'
CF, VF = CAL/'formal', V3/'formal'
def read(p): return json.loads(p.read_bytes())
def sha(p):
    digest = hashlib.sha256()
    with p.open('rb') as f:
        for data in iter(lambda: f.read(4 << 20), b''):
            digest.update(data)
    return digest.hexdigest()
def txt(s): return hashlib.sha256(s.encode()).hexdigest()
def vec(xs):
    a=array('i',list(xs)); assert a.itemsize==4
    if sys.byteorder!='little': a.byteswap()
    return hashlib.sha256(a.tobytes()).hexdigest()

POST_DIGIT = HERE.parent/'inputs/score-post-digit.json'

def post_digit_coordinates():
    """Derive only input tensors and the prediction cursor; the observed successor is audit-only."""
    previous=read(VF/'training/score.json')
    anchors=read(V3/'private/score-anchors.json')
    result={}
    for a in anchors:
        identity=a['id']
        key=a['archive_key']
        raw_path=CF/'raw/cache/unique'/key/'receipt.json'
        assert sha(raw_path)==a['original_receipt_sha256']
        raw=read(raw_path)
        mark=raw['mark']
        j=mark['index']
        emitted=raw['output_ids']
        assert len(emitted)>j+1 and emitted[:j]==mark['prefix_ids']==a['append_ids']
        digit=emitted[j]
        assert 15<=digit<=20 and digit==mark['digit_id']
        ids,mask,positions=previous[identity]['xyz']
        assert previous[identity]['raw_name']==key
        assert list(map(vec,(ids,mask,positions)))==a['layout_sha256']
        assert positions==list(range(len(ids))) and len(ids)==len(mask)==a['logit_index']+1
        result[identity]=dict(xyz=[ids+[digit],mask+[1],positions+[len(ids)]],logit_index=len(ids))
    assert len(anchors)==len(previous)==len(result)==24
    return result

def audit():
    export=read(CF/'verification/export-cache.json')
    for filename,d in export['hashes'].items(): assert sha(CF/'inputs/cache'/filename)==d
    scores=read(CF/'verification/cache-scores.json')
    archive=read(CF/'verification/coverage.json')
    assert archive['complete_both']==archive['safe']==5105 and len(scores)==archive['valid_directions']==10210
    assert sha(CF/'verification/cache-scores.json')==archive['scores_sha256']
    assert sha(CF/'verification/effective-blocks.json')==archive['blocks_sha256']
    blocks=read(CF/'verification/effective-blocks.json')
    masked=read(ENG/'judge-singlecal-20261129/amended/audit/masked-schedule.json')
    weights=read(ENG/'judge-continuous-20261123/phase2/checks/weights.json')['rows']
    locks={r['position']:r for r in read(ENG/'judge-singlecal-20261129/locks/candidates.json') if r['split']=='train'}
    slots=[v for b in blocks for v in b['pairs']]
    safe={v['row'] for v in slots if v['mask']}
    assert len(safe)==5105 and {v['row'] for v in slots if not v['mask']}=={2045,7637,8237}
    assert len(slots)==len({v['row'] for v in slots})==5108 and len(blocks)==len(masked)==1277
    assert all(len(b['pairs'])==b['denominator']==4 for b in blocks)
    with gzip.open(ENG/'judge-b1-20261123/sources/preference.jsonl.gz','rt') as f:
        labels={i:json.loads(line) for i,line in enumerate(f) if i in safe}
    schedules=read(CF/'inputs/cache/schedule.json')
    bykey={r['key']:r for r in schedules}
    prefixes=read(CF/'training/prefixes.json')
    assert len(bykey)==len(schedules)==10210 and set(scores)==set(bykey)==set(prefixes)
    total=Fraction();used_positions=set()
    for i,slot in enumerate(slots):
        old=masked[i//4]['pairs'][i%4];lock=locks[i];w=weights[i]
        assert all(slot[k]==v for k,v in old.items())
        assert slot['position']==i and slot['row']==lock['row']==w['row'] and slot['weight']==lock['weight']==[w['num'],w['den']]
        if not slot['mask']:continue
        raw=labels[slot['row']]; strength=raw['preference_strength']
        assert strength!=0 and raw['split']=='train' and int(strength>0)==slot['winner_slot']==lock['winner']
        total+=Fraction(*slot['weight'])
        for j in (0,1):
            k=f'{i:04d}-{j}';item=bykey[k];used_positions.add(k)
            assert txt(raw['prompt'])==lock['question_sha256']==item['prompt_sha256']
            assert txt(raw['response_'+str(j+1)])==lock['views'][j]['answer_sha256']==item['target_sha256']
    assert used_positions==set(bykey)
    root=CF/'inputs/cache';buf=(root/'ids.bin').read_bytes();mask=(root/'mask.bin').read_bytes()
    assert len(buf)==4*len(mask)==4*export['positions'] and max(mask)<=1
    def check_key(k):
        x=bykey[k];a=scores[k];mark=a['mark'];p=CF/'raw/cache/unique'/k
        assert sha(p/'receipt.json')==a['receipt_sha256']==prefixes[k]['cache_receipt']
        r=read(p/'receipt.json');assert r['raw_sha256']==a['logits_sha256']==sha(p/'logits.safetensors')
        assert r['model']=='original:3957bf39753cf01f98f6560295c4811c2b5df001' and r['protocol']==archive_pin and r['stage']=='cache' and not r['repeat']
        assert r['mark']==mark and r['output_ids'][:mark['index']]==prefixes[k]['prefix']==mark['prefix_ids']
        assert r['output_ids'][mark['index']]==mark['digit_id']==prefixes[k]['digit'] in range(15,21)
        assert all(r[name]==v for name,v in x.items())
        a0,n=x['offset'],x['n'];assert [hashlib.sha256(buf[4*a0:4*(a0+n)]).hexdigest(),vec(mask[a0:a0+n]),vec(range(n))]==x['layout_sha256']
        return n+len(mark['prefix_ids'])
    archive_pin=sha(CAL/'protocol-draft.json')
    with ThreadPoolExecutor(max_workers=6) as pool: lengths=list(pool.map(check_key,bykey))
    assert max(lengths)<=8192
    inp=read(VF/'checks/fit-input.json')
    for name,d in inp['files'].items():assert sha(VF/f'training/{name}.json')==d
    ce=read(VF/'training/ce.json'); dialogue=read(VF/'training/dialogue.json'); score=read(VF/'training/score.json')
    prov=read(VF/'checks/objective-provenance.json')
    join=read(VF/'private/bound-join.json');opens={k for k,r in ce.items() if r['kind']=='open'}
    assert len(ce)==440 and len(opens)==200 and opens==set(join['selected']['train'])
    assert len(dialogue)==len(score)==24 and set(dialogue)==set(join['selected']['KL'])
    provenance={r['id']:r for r in prov['rows']}
    assert set(ce)-opens==set(provenance) and all(txt(json.dumps(ce[k]['target']))==v['target'] for k,v in provenance.items())
    assert all(ce[k]['target'][-1] in (151643,151645) and len(ce[k]['prefix'])+len(ce[k]['target'])<=4096 for k in ce)
    openids={tuple(ce[k]['target']) for k in opens};assert len(openids)==1
    safety=read(VF/'checks/replay-safety.json')
    producer='7d1d42cdbb8814c00f69b1fbe0227e4657251e04700433042d929a49c5af761f'
    dialogue_stops=Counter()
    for k,d in dialogue.items():
        orig=read(VF/f'raw/D0-dialog/{k}.json')
        assert orig['model_sha256']==producer and orig['mode']=='dialog' and orig['eos']==d['eos']
        end=d['target'][-1] in (151643,151645)
        assert end==d['eos'] and (end or len(d['target'])==128)
        dialogue_stops['native_EOS' if end else 'cap128']+=1
        assert orig['output_ids']==d['target'] and txt(orig['text'])==d['text_sha']==safety['safe'][k]
    assert dialogue_stops=={'native_EOS':2,'cap128':22}
    post=read(POST_DIGIT)
    assert post==post_digit_coordinates() and set(post)==set(score)
    successors=Counter()
    continuing={}
    lengths_before=[]
    coordinates=[]
    for a in read(V3/'private/score-anchors.json'):
        k=a['archive_key'];x=bykey[k];first=x['offset'];n=x['n']
        ids=array('i');ids.frombytes(buf[4*first:4*(first+n)])
        if sys.byteorder!='little':ids.byteswap()
        extra=prefixes[k]['prefix'];xyz=[list(ids)+extra,list(mask[first:first+n])+[1]*len(extra),list(range(n+len(extra)))]
        assert xyz==score[a['id']]['xyz'] and list(map(vec,xyz))==a['layout_sha256']
        assert a['original_receipt_sha256']==scores[k]['receipt_sha256'] and k in used_positions
        raw=read(CF/'raw/cache/unique'/k/'receipt.json')
        generated=raw['output_ids'];j=raw['mark']['index'];digit=generated[j]
        assert raw['mark']==scores[k]['mark'] and generated[:j]==extra
        post_n=n+j+1
        expected=[list(ids)+generated[:j+1],list(mask[first:first+n])+[1]*(j+1),list(range(post_n))]
        assert post[a['id']]==dict(xyz=expected,logit_index=post_n-1)
        assert post_n<=4096 and post_n-1==a['logit_index']+1
        lengths_before.append(post_n-1);successor=generated[j+1];successors[successor]+=1
        coordinates.append(dict(anchor=a['id'],raw_receipt_sha256=a['original_receipt_sha256'],
                                physical_D_tokens=n,native_digit_index=j,native_digit_id=digit,
                                BT_digit_row=n+j-1,KL_next_token_row=post_n-1,
                                layout_sha256=list(map(vec,expected)),audit_only_next_token=successor))
        if successor not in (151643,151645):continuing[a['id']]=successor
    assert sum(successors[i] for i in (151643,151645))==23 and len(continuing)==1
    model=read(ENG/'judge-reference-interface-20261202/evidence/model-files.json')
    model={k:v for k,v in model.items() if '/assets/qwen/' in k}
    for k,record in model.items():assert (ROOT/k).stat().st_size==record['bytes'] and sha(ROOT/k)==record['sha256']
    assert len(model)==17
    return dict(base_files=len(model),base_bytes=sum(x['bytes'] for x in model.values()),
                chunks=1277,slots=len(slots),safe=len(safe),mask_rows=sorted(set(v['row'] for v in slots)-safe),
                direct_directions=len(lengths),natural_receipts_and_tensors=len(lengths),longest_physical_plus_prefix=max(lengths),
                original_L2_sum=[total.numerator,total.denominator],ce_origins=dict(Counter(x['origin'] for x in ce.values())),
                dialogue_anchors=len(dialogue),score_anchors=len(score),open_target_ids=list(next(iter(openids))),
                dialogue_stops=dialogue_stops,dialogue_trajectory_producer_sha256=producer,dialogue_teacher='raw Qwen (pending dynamic prefill)',
                post_digit=dict(coordinates=coordinates,path=str(POST_DIGIT.relative_to(ROOT)),sha256=sha(POST_DIGIT),anchors=len(post),
                                immediately_EOS=23,continued=continuing,observed_next_token_counts=dict(successors),
                                prefill_before=[min(lengths_before),max(lengths_before)],
                                prefill_after=[min(lengths_before)+1,max(lengths_before)+1]),
                base_KL_zero_measured=None)

if __name__ == '__main__':
    print(json.dumps(audit(),indent=2))
