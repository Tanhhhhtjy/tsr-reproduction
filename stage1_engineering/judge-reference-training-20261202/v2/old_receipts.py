"""Descriptive, CPU-only paired reparse of sealed old Cal-R first-pass receipts."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reference_v2 import EOS,reparse_old,legacy,REFERENCE_SRC

def read(path):
    return json.loads(path.read_bytes())

def run(tok):
    prev=REFERENCE_SRC.parent
    form=prev/'formal'
    links=read(form/'inputs/NEW-Cal-ref-links.json')
    by_id={r['id']:r for r in links if r['arm']=='R' and not r['repeat']}
    truth={t['id']:t for t in read(prev/'evidence/truth.json')}
    sources={s['source']:s['family'] for s in read(prev/'evidence/sources.json')}
    opens={q['id'] for q in read(prev/'evidence/new-open.json')}
    seal=read(form/'checks/NEW-Cal-ref-seal.json')['hashes']
    rows=[];counts=Counter();reasons=Counter()
    for key,r in sorted(by_id.items()):
        path=form/'raw/NEW-Cal-ref'/(r['key']+'.json')
        sha=hashlib.sha256(path.read_bytes()).hexdigest()
        assert sha==seal[r['key']]
        d=read(path);ids=d['output_ids'];eos=ids[-1] in EOS
        assert d['eos']==eos and d['cap']==128
        body=tok.decode(ids[:-1] if eos else ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
        assert d['text']==body and list(legacy.parse_reference(tok,body,eos))==d['reference']
        new=reparse_old(tok,ids)
        t=truth.get(key)
        section='open' if key in opens else t['surface']
        good=bool(t and new.status=='value' and legacy.previous.is_true(new.value,t['value']))
        final=next((s for s in reversed(body.split('\n')) if s.strip()),'')
        literal=bool(t and final.startswith('Reference: ') and legacy.previous.is_true(final[len('Reference: '):],t['value']))
        counts[(section,d['reference'][0],new.status)]+=1
        if section=='primary' and d['reference'][0]=='format':
            reasons[(new.status,new.reason,good,literal)]+=1
        if not eos:assert new.status=='cap' and new.value is None
        rows.append(dict(id=key,sha256=sha,section=section,family=sources[t['source']] if t else None,archived_steps=len(ids),native_EOS=eos,old_route=d['reference'][0],v2_parse_only=new.status,reason=new.reason,literal_final_true=literal if t else None,unique_contract_value_true=good if t else None))
    primary=[r for r in rows if r['section']=='primary']
    formfail=[r for r in primary if r['old_route']=='format']
    assert len(rows)==124 and len(primary)==96 and len(formfail)==20
    return dict(scope='parse-only, old three-line prompt/cap128; never a parent baseline or a reranked result',old_input_sha256=hashlib.sha256((form/'checks/NEW-Cal-ref-seal.json').read_bytes()).hexdigest(),rows=rows,all_transitions=[[*k,n] for k,n in sorted(counts.items())],old_format_breakdown=[[*k,n] for k,n in sorted(reasons.items())],old_format_failures=len(formfail),old_format_literal_correct=sum(r['literal_final_true'] for r in formfail),old_format_v2_valid=sum(r['v2_parse_only']=='value' for r in formfail),old_format_v2_valid_and_correct=sum(r['unique_contract_value_true'] for r in formfail),primary_old_cap_unchanged=sum(r['old_route']==r['v2_parse_only']=='cap' for r in primary))
