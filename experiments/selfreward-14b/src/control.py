"""Aggregate control gates. Contract examples below are artificial syntax tests."""
import json
import math
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
class Alphabet:
    all_special_ids = {0}

    def decode(self, values, **kw):
        return ''.join(chr(c) for c in values)

def parser_contract(version):
    code = runpy.run_path(str(ROOT / 'gemma-controls' / version / 'contract.py'))
    code['configure'](list(map(ord,'012345')), [0], [0])
    tok = Alphabet()
    parse = lambda s: code['markers'](tok, list(map(ord,s))+[0])
    pre = 'Criteria: x\nCheck A: y\nCheck B: z' if version=='v3' else 'x'
    for i in range(6):
        for j in range(6):
            t = f'{pre}\nScore A: {i}\nScore B: {j}'
            assert parse(t)==[t.index('Score A: ')+9,t.index('Score B: ')+9]
            assert parse(t[:-1]+'6') is None
            assert parse(t+'\nScore A: 0') is None
            assert parse(t.replace('Score B:', 'Score A:')) is None
            assert code['markers'](tok, list(map(ord,t))) is None
    return 36*5

def score_health(z):
    return z['min_Z']>=.5 and z['mean_Z']>=.9

def compare_gate(z):
    return dict(readout=z['valid']==48 and z['n_digits']==96 and score_health(z),
                objective=z['objective']==8 and z['singles']>=14,
                identical=z['identical']==8, equivalent=z['near']>=6 and z['wide']==0)

def utility(six):
    """Six digit logits to T=3 expected score. Z uses the full-vocabulary T=1 normalizer."""
    assert len(six)==6 and all(map(math.isfinite,six))
    w=[math.exp((a-max(six))/3) for a in six]
    return sum(i*x for i,x in enumerate(w))/sum(w)

def rebuild():
    assert utility([0]*6)==2.5
    out={}
    for name in ('main','gemma-controls/v2','gemma-controls/v3','gemma-controls/v4'):
        rec=json.loads((ROOT/name/'SUMMARY.json').read_bytes())
        assert rec['open_adjudication']['completed']==0 and rec['open_adjudication']['win_rates'] is None
        assert rec['route'].startswith('STOP_GEMMA')
        if name=='main':
            g=rec['control']['V1']
            assert g['max_label_count']==g['n']==32 and score_health(g)
            assert (g['objective_pairs']==8 and g['identical_pairs']==8)==g['passed']==False
            out['V1']=dict(passed=False)
        else:
            v=name[-2:]
            assert all(z['passed'] for z in rec['technical'].values())
            out[v.upper()]={'synthetic_format_assertions':parser_contract(v)}
            for key,g in rec['control'].items():
                assert compare_gate(g)==g['gates'] and all(g['gates'].values())==g['passed']
                out[v.upper()][key]=g['passed']
            assert not all(g['passed'] for g in rec['control'].values())
    assert out['V4']['Known'] and not out['V4']['Holdout']
    return out
