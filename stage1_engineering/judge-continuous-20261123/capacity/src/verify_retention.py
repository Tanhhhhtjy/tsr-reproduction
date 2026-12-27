"""Rebuild the paired gate from serialized outputs and fixed per-prompt evidence."""
import hashlib
import json
import random
import statistics
from pathlib import Path
from paths import OUT, OLD, arm_dir, load, sha, put
from format_measure import grade_receipt, ITEM, TASK
from retention_scores import score_assistant, REFUSAL
from route import retention


def paired(left, right):
    n = len(left)
    assert len(right) == n == 200
    delta = [int(b)-int(a) for a,b in zip(left,right)]
    rng = random.Random(20261123)
    samples = sorted(sum(delta[i] for i in rng.choices(range(n),k=n))/n for _ in range(1000))
    return dict(point=sum(delta)/n,lo=samples[24],hi=samples[974])


def verify(arm, source, records, raw):
    profiles = {}
    for name, cases in source:
        ids = [i for i,_ in cases]
        assert len(set(ids)) == len(ids) == 200
        profiles[name] = {}
        for label in ['B0',arm]:
            grades = raw[name]['grades'][label]
            assert [g['i'] for g in grades] == ids
            for (i,r),g in zip(cases,grades):
                p = OUT/'retention'/label/name/f'{i}.json'
                if not p.is_file():
                    assert (i,name)==(ITEM,TASK) and g==grade_receipt(label)
                    continue
                v = load(p)
                assert g['sha256']==sha(p) and v['arm']==label and v['index']==i and v['task']==name
                assert v['output_ids_sha256']==hashlib.sha256(json.dumps(v['output_ids'],separators=(',',':')).encode()).hexdigest()
                assert len(v['output_ids'])==v['new_tokens']==g['tokens'] and len(v['text'])==g['chars']
                assert g['eos']==v['eos'] and g['cap']==v['cap_hit'] and g['eos']!=g['cap']
                assert g['empty']==(not v['text'].strip()) and g['refusal']==bool(REFUSAL.search(v['text']))
                assert all(g[k]==val for k,val in score_assistant(name,r,v['text']).items())
            profiles[name][label] = {k:statistics.mean(g[k] for g in grades) for k in ('ok','tokens','chars','eos','cap','empty','refusal')}
        def contrast(key):
            return paired(*[[g[key] for g in raw[name]['grades'][who]] for who in ('B0',arm)])
        assert records[name] == dict(**contrast('ok'),empty_gain_lo=contrast('empty')['lo'],refusal_gain_lo=contrast('refusal')['lo'])
        assert raw[name]['empty']==contrast('empty') and raw[name]['refusal']==contrast('refusal')
    put(arm_dir(arm)/'retention-verification.json',dict(verified=True,rows_each=200,arms=['B0',arm],profiles=profiles,
        records=records,decision=retention(records),source_sha256=sha(Path(__file__)),validator=sha(OLD/'validator-lock.json')))
