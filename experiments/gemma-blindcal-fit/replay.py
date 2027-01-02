"""Gemma-Cal v1, standard-library verification of a fixed, redacted numerical record."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import math
import statistics

BASE = Path(__file__).resolve().parent
PANELS = ('known', 'holdout', 'fresh')
TYPES = ('objective', 'identical', 'equivalent')
PRIOR = ('STOP_GEMMA_INSTRUMENT', 'STOP_GEMMA_V2_INSTRUMENT',
         'STOP_GEMMA_V3_INSTRUMENT', 'STOP_GEMMA_V4_INSTRUMENT',
         'STOP_GEMMA_PREP_NUMERICAL', 'STOP_GEMMA_NUMFIX')


def read(name):
    b = (BASE / name).read_bytes()
    return [json.loads(line) for line in b.splitlines()] if name.endswith('jsonl') else json.loads(b)


def check_hashes():
    files = set()
    for line in (BASE / 'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        digest, name = line.split('  ')
        assert name == Path(name).name and name not in files
        assert hashlib.sha256((BASE / name).read_bytes()).hexdigest() == digest, name
        files.add(name)
    assert files == {'cache.json', 'steps.jsonl', 'leases.jsonl', 'controls.jsonl',
                     'format_counts.json', 'replay.py', 'README.md', 'REPLAY.md',
                     'TABLES.md', 'REPORT.md', 'SUMMARY.json'}


def cache():
    x = read('cache.json')
    eligible = {}
    issued = lost = 0
    for s in ('short', 'long'):
        row = x['strata'][s]
        assert sum(row.values()) == 512 and min(row.values()) >= 0
        eligible[s] = 512 - row['no_reference'] - row['one_order_failed'] - row['both_orders_failed']
        assert eligible[s] == row['both_valid']
        issued += 2 * (512 - row['no_reference'])
        lost += row['one_order_failed'] + 2 * row['both_orders_failed']
    assert issued == 2 * x['valid_references'] and lost == x['missing_marker']
    assert x['longest'] <= 5760
    m = min(eligible.values())
    return dict(eligible=eligible, passed=m >= 448, m_bal=m, repeat_per_side=512-m,
                scheduled_each=4*128, unique_training_pairs=2*m, reference=x['valid_references'],
                directions=issued, valid_directions=issued-lost, missed=lost)


def train():
    steps = read('steps.jsonl')
    assert len(steps) == 128
    bins = []
    for i, v in enumerate(steps, 1):
        assert i == v['step'] and all(math.isfinite(w) for w in v.values())
        lr = 1e-5 * i/8 if i <= 8 else 1e-6 + 9e-6 * math.cos(math.pi*(i-8)/240)**2
        assert abs(lr-v['lr']) < 1e-16
        # Average over both orders; BT has half of the total mass.
        loss = (2*(v['bt_AB'] + v['bt_BA'] + v['sft_Q']) + v['sft_AB'] + v['sft_BA'])/8
        assert abs(loss-v['loss']) < 1e-12
        norm = v['preclip']
        assert norm > 0 and v['spare_gib'] > 0
        assert abs(norm * min(1, 1/(norm+1e-6)) - v['postclip']) < 5e-5
    for i in range(0,128,32):
        z = steps[i:i+32]
        avg = lambda k: round(math.fsum(v[k] for v in z)/len(z), 8)
        bins.append(dict(first=i+1,last=i+32,weighted=avg('loss'),preclip=avg('preclip'),
                         clipped=sum(v['preclip']>1 for v in z)))
    return dict(steps=len(steps), windows=bins, clipped=sum(t['clipped'] for t in bins),
                minimum_spare_gib=round(min(v['spare_gib'] for v in steps),6),
                max_rank_sync_median_ms=round(1000*statistics.median(v['reduce_s'] for v in steps),6))


def panel(data, cnt):
    assert [v['number'] for v in data] == [f'{i:02}' for i in range(24)]
    assert [v['category'] for v in data] == [k for k in TYPES for _ in range(8)]
    z = []
    singles = hard = near = wide = reverse = weak = 0
    usable_same = 0
    valid = Counter()
    for row in data:
        cat = row['category']
        a,b = row['f'],row['r']
        for diff,values in [(a,row['z_f']), (b,row['z_r'])]:
            if diff is None:
                assert values is None
            else:
                assert -5 <= diff <= 5 and len(values)==2 and all(0 <= t <= 1 for t in values)
                z.extend(values)
                valid[cat] += 1
        if a is None or b is None:
            assert row['delta'] is None
            continue
        delta = (a-b)/2
        assert row['delta'] == delta
        if cat == 'objective':
            # Canonical orientation. No original answer position is distributed.
            hard += int(delta >= .50)
            singles += int(a>0) + int(b<0)
            reverse += int(delta<0)
            weak += int(0<delta<.5)
        elif cat == 'identical':
            usable_same += int(delta==0)
        else:
            near += int(abs(delta)<.15)
            wide += int(abs(delta)>=.50)
    for cat in TYPES:
        q = cnt[cat]
        assert q['natural'] == q['directions'] == 16
        assert q['two_naked'] == q['missing_both'] == 16-valid[cat]
        assert q['argmax_ok'] == 2*valid[cat]
    same = cnt['identical']['same_valid_rows']
    assert cnt['identical']['same_generation']==8 and same==usable_same
    total = sum(valid.values())
    assert len(z)==total*2
    gates = dict(readout=total==48 and len(z)==96 and min(z)>=.50 and math.fsum(z)/96>=.90,
                 objective=hard==8 and singles>=14, identical=same==8, equivalent=near>=6 and wide==0)
    return dict(valid=total, digits=len(z), min_Z=round(min(z),10), mean_Z=round(math.fsum(z)/len(z),10),
                objective=hard,singles=singles,opposite=reverse,weak=weak,identical=same,near=near,wide=wide,
                missing={k:16-valid[k] for k in TYPES},gates=gates,passed=all(gates.values()))


def resource():
    rows = read('leases.jsonl')
    assert [v['n']for v in rows]==list(range(1,13))
    counts = Counter()
    for q in rows:
        assert q['confirmed'] and 0 < q['seconds'] <= 2100-350 and q['min_available_gib']>=220
        assert q['status'] == ('INCOMPLETE' if q['n']==3 else 'SEGMENT_SEALED')
        a,b = q['worker_units']
        if q['n']==3:
            assert a==b==0
        if q['stage']=='train':
            assert a==b
        counts[q['stage']] += a if q['stage']=='train' else a+b
    assert counts==dict(fit_ref=1024,fit_cmp=2048,train=128,controls_ref=64,controls_cmp=144)
    return dict(leases=len(rows),gpu_hours=round(math.fsum(t['seconds'] for t in rows)/1800,8),
                min_buffer_seconds=round(2100-max(q['seconds']for q in rows),6),
                confirmed=sum(q['confirmed']for q in rows),completed=dict(counts))


def recompute():
    c=cache()
    assert c['passed']
    records=read('controls.jsonl')
    assert len(records)==72
    fmt=read('format_counts.json')
    panels={p:panel([x for x in records if x['panel']==p],fmt[p]) for p in PANELS}
    missing={k:sum(p['missing'][k] for p in panels.values()) for k in TYPES}
    assert not all(x['passed']for x in panels.values()), 'No authorization for another stage in this record'
    return dict(route='STOP_GEMMA_CAL_CONTROL',historical_stops=list(PRIOR),cache=c,training=train(),
                controls=panels,missing=missing,total_missing=sum(missing.values()),resource=resource(),
                unopened=dict(hs2_assay=256,student_outputs=2295))


def serialize(result):
    return (json.dumps(result,allow_nan=False,indent=2,sort_keys=True)+'\n').encode('ascii')


if __name__=='__main__':
    import sys
    if not __debug__:
        raise SystemExit('Run Python with assertions enabled')
    assert len(sys.argv)==1
    check_hashes()
    data=serialize(recompute())
    assert (BASE/'SUMMARY.json').read_bytes()==data
    sys.stdout.buffer.write(data)
