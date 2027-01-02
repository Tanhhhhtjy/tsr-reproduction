"""Standard-library CPU audit. Input data are orientation-normalized scalar receipts."""
import collections
import hashlib
import json
import math
from pathlib import Path
import sys

if not __debug__:
    raise RuntimeError("Keep assertions enabled")
ROOT = Path(__file__).resolve().parent
PACKS = ('known', 'holdout', 'fresh', 'fresh_v2')
KINDS = ('objective', 'identical', 'equivalent')

def text(name):
    return (ROOT / name).read_text(encoding='utf-8')

def rows(name):
    return [json.loads(line) for line in text(name + '.jsonl').splitlines()]

def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify_manifest():
    lines = [row.split('  ', 1) for row in text('SHA256SUMS').splitlines()]
    names = {p.name for p in ROOT.iterdir() if p.is_file() and p.name != 'SHA256SUMS'}
    assert len(lines) == len(names) and {name for _, name in lines} == names
    for expected, name in lines:
        assert sha((ROOT / name).read_bytes()) == expected, name

def pair(row):
    f, r = row['f'], row['r']
    assert (f is None) == (r is None)
    for x in (f, r):
        if x and x['ok']:
            assert -5 <= x['gap'] <= 5
            assert len(x['Z']) == len(x['top']) == 2
            assert all(0 <= z <= 1 for z in x['Z'])
        else:
            assert x is None or x == {'ok': False}
    d = (f['gap'] - r['gap']) / 2 if f and f['ok'] and r['ok'] else None
    assert row['delta'] == d
    return d

def exact(g, l):
    n = g + l
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(g,l)+1)) / 2**n)

def diagnosis(data):
    assert sorted(t['i'] for t in data) == list(range(64))
    paired, strict, natural = [], [], []
    for x in data:
        n, g = x['natural'], x['gold']
        dn = pair(n)
        assert x['first_ok'] == (n['f'] is not None)
        natural.extend(y for y in (n['f'],n['r']) if y is not None)
        if x['kind'] == 'objective':
            dg = pair(g)
            strict.append((dn,dg))
            if dn is not None and dg is not None:
                paired.append((dn,dg,*[sum(y[o]['double_zero'] for o in ('f','r')) for y in (n,g)]))
        else:
            assert x['kind'] in KINDS[1:] and g is None
    assert len(strict) == 32 and len(paired) == 31
    out = dict(first_ok=sum(t['first_ok'] for t in data), natural_runs=len(natural),
               natural_valid=sum(x['ok'] for x in natural), gold_runs=2*len(strict),
               leading_integer=dict(collections.Counter(t['leading'] for t in data if t['gold'])),
               strict_n=len(strict), correct_all=[sum(p[i] is not None and p[i]>0 for p in strict) for i in (0,1)])
    for name, subset in [('paired',paired),('both_orders_00',[x for x in paired if x[2]==2]),
                         ('rest',[x for x in paired if x[2]<2])]:
        t = {'n':len(subset), 'zero_orders':[sum(x[i] for x in subset) for i in (2,3)],
             'none_left':sum(x[3]==0 for x in subset)}
        for key, threshold in [('right',lambda x:x>0),('wide',lambda x:x>=.5)]:
            b = [(threshold(x),threshold(y)) for x,y,_,_ in subset]
            g,l = b.count((False,True)),b.count((True,False))
            t[key] = dict(pre=sum(x for x,y in b),post=sum(y for x,y in b),gain=g,loss=l,p=exact(g,l))
        out[name] = t
    return out

def controls(data):
    m = {}
    before = after = recovered = new = 0
    hist = {'cal_v1':0,'cal_v2':0}
    for p in PACKS:
        a = [t for t in data if t['pack'] == p]
        assert sorted(t['i'] for t in a) == list(range(24))
        z, top = [], []
        correct = singles = same = near = wide = count = 0
        for t in a:
            assert t['kind'] == KINDS[t['i']//8]
            assert (t['zero'] is None) == (p not in PACKS[:2])
            assert (t['cal_v1'] is None) == (p == 'fresh_v2')
            d = pair(t)
            for j,o in enumerate(('f','r')):
                side = t[o]
                count += side['ok']
                if side['ok']:
                    z.extend(side['Z'])
                    top.extend(side['top'])
                if t['cal_v1'] is not None:
                    v = t['cal_v1']['valid'][j]
                    before += not v
                    after += not side['ok']
                    recovered += not v and side['ok']
                    new += v and not side['ok']
            if t['kind'] == 'objective':
                if t['cal_v1'] is not None:
                    hist['cal_v1'] += t['cal_v1']['delta'] is not None and t['cal_v1']['delta'] >= .5
                    hist['cal_v2'] += d is not None and d >= .5
                if d is not None:
                    correct += d >= .5
                    singles += int(t['f']['gap'] > 0) + int(t['r']['gap'] < 0)
            elif t['kind'] == 'identical':
                same += t['identical_bits'] and d == 0
            elif d is not None:
                near += abs(d) < .15
                wide += abs(d) >= .5
        metrics = dict(valid=count, readings=len(z), top=sum(top), min_Z=min(z), mean_Z=math.fsum(z)/len(z),
                       objective=correct, singles=singles, identical=same, near=near, wide=wide)
        gates = dict(readout=count==48 and len(z)==sum(top)==96 and min(z)>=.5 and metrics['mean_Z']>=.9,
                     objective=correct==8 and singles>=14, identical=same==8, equivalent=near>=6 and wide==0)
        m[p] = dict(metrics=metrics,gates=gates,passed=all(gates.values()))
    assert len(data)==96
    return m, dict(directions=144,missing_v1=before,missing_v2=after,recovered=recovered,new=new,strict=hist)

def training(a):
    assert [t['step'] for t in a]==list(range(1,129))
    for t in a:
        loss = (.25*(t['bt_AB']+t['bt_BA']+t['sft_Q'])+.10*(t['sft_AB']+t['sft_BA'])+.05*t['marker'])
        assert math.isclose(loss,t['loss'],rel_tol=1e-12) and all(math.isfinite(v) for v in t.values())
        assert abs(t['postclip']-min(1.,t['preclip']))<1e-5
    means = {k:round(math.fsum(t[k] for t in a)/len(a),10) for k in a[0] if k!='step'}
    return dict(steps=len(a), mean=means, first=a[0]['loss'],last=a[-1]['loss'], clipped=sum(t['preclip']>1 for t in a),
        marker_positions=len(a)*8*2*8,minimum_spare_GiB=min(t['spare_gib'] for t in a))

def resources(a):
    assert [t['n'] for t in a] == list(range(1,6))
    assert [t['stage'] for t in a] == ['diag_ref','train','train','controls_ref','controls_cmp']
    for t in a:
        assert math.isclose(t['held_s']+t['reserve_s'],2100) and t['reserve_s']>=350
        assert t['handoff_confirmed'] and t['min_available_gib']>=220
    assert sum(a[0]['worker_units'])==64 and sum(a[0]['cmp'])==190
    assert [sum(t['worker_units'][j] for t in a[1:3]) for j in (0,1)]==[128,128]
    assert [sum(t['worker_units']) for t in a[3:]]==[88,192]
    return dict(leases=len(a),gpu_h=round(math.fsum(t['held_s'] for t in a)/1800,12),
                min_reserve_s=min(t['reserve_s'] for t in a),all_returned=True)

def compute():
    h = json.loads(text('history.json'))
    assert not h['assay_open'] and h['student_read']==h['api']==0 and len(h['stops'])==7
    m, old = controls(rows('controls'))
    route = 'REQUIRES_ASSAY' if all(t['passed'] for t in m.values()) else 'STOP_GEMMA_CAL_V2_CONTROL'
    assert route=='STOP_GEMMA_CAL_V2_CONTROL'
    return dict(route=route, historical_stops=h['stops'],unopened=dict(hs2_assay=256,student_outputs=2295),
        controls=m, prior_three=old, diagnostic=diagnosis(rows('diagnosis')), training=training(rows('steps')),
        resources=resources(json.loads(text('resources.json'))))

if __name__=='__main__':
    verify_manifest()
    out=encode(compute())
    assert out == (ROOT/'SUMMARY.json').read_bytes()
    sys.stdout.buffer.write(out)
