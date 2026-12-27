"""Independent aggregation of the receipt decisions and trial resource estimates; CPU only."""
import hashlib,json,re
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer
R=Path(__file__).resolve().parent
P=R.parent; E=P.parent
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    result=load(R/'replay.json');manifest=load(P/'pilot/raw-manifest.json'); rows=[json.loads(x) for x in (R/'draw-decisions.jsonl').read_text().splitlines()]
    for f,h in result['inputs_and_code_sha'].items():assert sha(E/f)==h,(f,h)
    assert result['decisions_sha']==sha(R/'draw-decisions.jsonl')
    assert len(rows)==len({(r['key'],r['draw']) for r in rows})==len(manifest)==2304
    for r in rows:
        ref=manifest[r['key']+'/'+str(r['draw'])]
        assert (r['old'],r['receipt_sha'])==(ref['decision'],ref['receipt_sha'])
        assert r['retained']==(r['old']=='OK' and r['new_clause_check']=='OK')
    for field,expected in result['slices'].items():
        bits=field.split('/')
        def matches(r):
            return field=='all' or (bits[0] in ('style','family') and r[bits[0]]==bits[1]) or (bits[0]=='cell' and [r['family'],r['style']]==bits[1:]) or (bits[0]=='polarity' and str(r['positive'])==bits[1])
        rs=[r for r in rows if matches(r)]
        assert expected['directions']==len({r['key'] for r in rs})
        for prefix,pred in [('old',lambda r:r['old']=='OK'),('new',lambda r:r['retained'])]:
            keep=[r for r in rs if pred(r)]
            assert expected[prefix+'_draws']==len(keep) and expected[prefix+'_directions']==len({r['key'] for r in keep})
            if 'views' in expected:
                assert expected['views']==len({r['view'] for r in rs})
                kept_keys={(r['view'],r['key']) for r in keep}
                assert expected[prefix+'_both']==sum(n==2 for n in Counter(v for v,k in kept_keys).values())
    seen={r['receipt_sha']:r for r in rows}; review=load(P/'pilot/blind/final-join.json')['rows']
    c=Counter(r['final_verdict']+'/'+('kept' if seen[r['trace_sha']]['retained'] else 'rejected') for r in review)
    assert dict(c)==result['review_matrix']
    historical=load(P/'checks/layout.json')
    config=load(P/'protocol.json'); t=Tokenizer.from_file(str(E/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'))
    instruction=(R/'INSTRUCTION_REVIEW.md').read_text().split('~~~text\n')[1].split('\n~~~')[0]
    tail=config['interface']['chat_tail']
    nold=len(t.encode(config['interface']['instruction']+tail,add_special_tokens=False).ids)
    nnew=len(t.encode(instruction+tail,add_special_tokens=False).ids)
    table={}
    for name,dirs in [('closed',768),('public',574),('pool',112),('independent_K8',2304)]:
        low,high=(55,105) if name=='independent_K8' else (60,120)
        table[name]={'directions_or_draws':dirs,'assumed_tokens':[low,high],'gpu_hours':[dirs*low/10.8444535755/3600,dirs*high/9.66767928001/3600],'cap192_hours_at_slow_measured_rate':dirs*192/9.66767928001/3600}
    projected={k:v+nnew-nold for k,v in historical['max_with_192'].items()}
    assert max(projected['held'],projected['original_public_pool'])<=4096 and max(projected['human'],projected['program'])<=8192
    assert 'Ran 8 tests' in (R/'tests.log').read_text() and (R/'tests.log').read_text().strip().endswith('OK')
    o=dict(status='PASS',cpu_only=True,independent_slice_recounts=len(result['slices']),sha={f.name:sha(f) for f in (R/'claim_filter.py',R/'replay.py',R/'tests.py',R/'replay.json',R/'blind-power.json',R/'tests.log',R/'verify.py')},instruction_sha=hashlib.sha256(instruction.encode()).hexdigest(),suffix_with_chat_tail_tokens=[nold,nnew],projection_on_archived_layouts_including_cap=projected,historical_layout_sha=sha(P/'checks/layout.json'),estimates=table,blind_labels_by_original_receipt=dict(c))
    (R/'verification.json').write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
