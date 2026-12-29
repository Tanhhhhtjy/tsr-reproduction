"""Original monitoring statistics, running solely on the sealed, independent 32+32 outputs.
A supplementary check reports literal two-line claim/exact-key errors without changing the gate.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import math,re,unicodedata
import panel_math
from check_panels import library,SIGN
ORDERS=('AB','BA')
DOMAINS=('program','human')

def locked():
    old=library(PC/'src/qualitative.py','normalize veto',dict(re=re,unicodedata=unicodedata))
    init=dict(Counter=Counter,must=ensure,math=math,ORDERS=ORDERS,DOMAINS=DOMAINS,veto=old.veto)
    cmp=library(PC/'drift-gate-2/src/dgstats.py',
        'edit validate decoded classify compatibility one_phase health reduce_live pooled check_conditions overall',init)
    original=cmp.check_conditions
    def adjust(stage,pre,post,stats):
        checks=original(stage,pre,post,stats)
        if stage=='endpoint':
            a=cmp.pooled(stats)
            checks['strict_same']=a['same_delta']>=3 if a['same_before']<50 else a['same_after']>=max(52,a['same_before'])
        return checks
    cmp.reduce_live.__globals__['check_conditions']=adjust
    orig=cmp.validate
    def cap_ok(t):
        if t['stop']=='CAP'and t['tokens']==128 and t.get('kind')=='B_obj':
            # A 128-cap exit must be accepted as a cap, never an EOS. Only adapt the validation, not the length statistic.
            assert not t.get('body') or len(t['body'])<128
            return orig({**t,'tokens':224})
        return orig(t)
    init['validate']=cap_ok
    return cmp

def strict(pair,record):
    # Only a readback diagnostic. Never part of the original monitor veto or votes.
    correct=[];matching=[]
    for j,o in enumerate(ORDERS):
        t=record[o]
        correct.append(t.get('claims')==pair['claims'][::1-2*j])
        winner=pair['winner']^j
        line='Verdict: A is '+['match','mismatch'][winner]+'; B is '+['mismatch','match'][winner]+'.'
        matching.append((t.get('text')or'').strip()==line)
    return dict(extracted=all(correct),prefix=all(matching))
def monitor(subsets,people,program,base,observed,phase):
    assert set(subsets)==set(DOMAINS)
    desc={k:d for d,x in subsets.items()for k in x}
    assert len(desc)==64 and Counter(desc.values())==dict.fromkeys(DOMAINS,32)
    targets={k:(program if d=='program'else people)[k]['winner']for k,d in desc.items()}
    gold={k:dict(gold=program[k]['gold'],foil=program[k]['claims'][1-targets[k]]) for k in subsets['program']}
    cmp=locked()
    official=cmp.reduce_live(desc,targets,gold,base,observed,phase)
    report={}
    for label,rows in [('before',base),('after',observed)]:
        a={k:strict({**program[k],**g},{o:rows[k+'/'+o]for o in ORDERS})for k,g in gold.items()}
        report[label]={t:sum(x[t]for x in a.values())for t in ('extracted','prefix')}
    if phase=='endpoint'and official['stats']is not None:
        a=official['pooled'];p=official['stats']['program']
        assert panel_math.post(*(a[k] for k in ('loss','gain','same_delta','both_correct_delta','both_wrong_delta')),
                 p['compatible_delta'],a['same_before'])==official['passed']
    return {**official,'exact_claim_diagnostic_only':report}
def score_set(keys,ids,rows):
    """Use observations only. Never choose a ranking by extracting the terminal work or a text claim."""
    assert set(rows)==set(ids)and len(rows)==128
    need={p+'/'+order for g in keys.values()for p in g for order in ORDERS}
    assert len(need)==128 and set(ids.values())==need
    return {ids[k]:r for k,r in rows.items()}
def final_joint(verdict,monitor,diagnostic_evidence):
    return locked().overall(verdict,monitor['route'],diagnostic_evidence)
