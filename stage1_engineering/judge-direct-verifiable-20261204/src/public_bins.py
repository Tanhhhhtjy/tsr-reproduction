"""Engineering task-type metadata for paired debit reporting. Only questions enter."""
import hashlib
from study import *
QUESTIONS=ENG/'judge-reference-interface-20261202/evidence/regression-questions.json'
OPEN_WITNESS=ENG/'judge-reference-interface-20261202/evidence/public-open-witness.json'
CLOSED={8685,8690,8695,8700,8702,8717,8729,8731,8755,8796,8803,8843,8846,8855,8874,8892,8900,8916,8922,8930,8951,8954,8966,8978,8983,8985,8991,8992,8998,9003,9004,9005,9009,9010,9011,9013,9016,9017,9018,9042,9064,9066,9067,9071,9079,9086,9106}
MIXED={8680,8686,8694,8703,8713,8714,8736,8738,8747,8763,8771,8777,8781,8790,8799,8806,8828,8829,8835,8838,8863,8879,8884,8894,8895,8906,8907,8917,8925,8932,8940,8942,8961,8972,8996,8999,9001,9002,9006,9007,9037,9039,9040,9047,9050,9073,9110}
def public_bins():
    rows=read(QUESTIONS)
    witness={r['id']:r['prompt_sha256'] for r in read(OPEN_WITNESS)}
    ids={int(r['id'][4:]) for r in rows if r['id'].startswith('hs2-')}
    assert len(ids)==287 and not CLOSED&MIXED
    result={}
    for r in rows:
        k=r['id']; sha=hashlib.sha256(r['question'].encode()).hexdigest()
        if k.startswith('anchor-'):continue
        if k in witness:assert sha==witness[k]
        n=int(k[4:])
        label='open' if k in witness else 'closed' if n in CLOSED else 'mixed' if n in MIXED else 'open'
        result[k]={'question_sha256':sha,'stratum':label,'original_OPEN_witness':k in witness}
    return result
