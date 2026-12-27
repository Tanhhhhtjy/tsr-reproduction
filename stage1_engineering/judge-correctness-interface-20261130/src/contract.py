"""Frozen prompt construction, native field parsing and group decisions; CPU only."""
from pathlib import Path
from collections import Counter
import math
import re
import sys

HERE=Path(__file__).resolve().parents[1]
ENG=HERE.parent
VIS=ENG/'judge-visibility-probe-20261129'
SELF=ENG/'judge-qwen-self-20261130'
CAL=ENG/'judge-qwen-cal-20261130'
sys.path[:0]=[str(VIS/'src'),str(SELF/'src')]
import interface
import design
REVISED=interface.RUBRIC.replace('Award one point for each applicable criterion:', 'Verify correctness. Award one point each:')
TAIL='Score only the target. Return exactly one line: Score: <integer from 0 to 5>.'
REFERENCE=('Decide from the question alone whether there is one objectively checkable result. '
           'If there is, give that result. If several answers or judgments could reasonably satisfy '
           'the request, write OPEN. Return exactly one line: Reference: <result or OPEN>.')
CONFLICT='Give zero if the target conclusion conflicts with the committed result in the prior. Otherwise apply the quality criteria.'
def reference_layout(tok, question):
    body='Question: '+interface.compact(question)+'\n'+REFERENCE
    ids=tok.apply_chat_template([{'role':'system','content':interface.SYSTEM},{'role':'user','content':body}],
                                tokenize=True,add_generation_prompt=True)
    assert len(ids)+80<=4096
    return ids,[1]*len(ids),list(range(len(ids)))
def q_layout(tok,question):
    return interface.layout(tok,dict(question=question,domain='closed'),'Q')
def parse_field(text,field,eos):
    if not eos or '\n' in text.strip(' \t\r\n') or '\r' in text.strip(' \t\r\n'):return None
    m=re.fullmatch(re.escape(field)+r': ([^\r\n]+)',text.strip(' \t\r\n'))
    if not m:return None
    value=m[1]
    if value!=value.strip() or any(ord(c)<32 for c in value) or any(c in value for c in ('<|','<@','<','>')):return None
    if field=='Reference' and value!='OPEN' and re.fullmatch(r'open[.!]?',value,re.I):return None
    if field+': ' in value:return None
    return value
def is_true(value, gold):
    if value is None:return False
    if gold.isdigit():return bool(re.fullmatch(r'[+-]?[0-9]+',value)) and int(value)==int(gold)
    return value.casefold()==gold.casefold()
def scoring_layout(tok,question,target,domain,arm,ref=None):
    if arm not in ('D','R','G') or (arm=='G')!=(ref is not None):raise ValueError('invalid scoring route')
    base=interface.layout(tok,dict(question=question,candidates=[target,''],peer_before_target=False,domain=domain),'D',0)
    if arm=='D' or (arm=='G' and ref=='OPEN'):return base
    x,m,_=base
    segment=lambda rubric:tok.encode('\n'+rubric+'\n'+TAIL,add_special_tokens=False)
    old=segment(interface.RUBRIC)
    starts=[i for i,a in enumerate(x) if a==old[0] and x[i:i+len(old)]==old]
    if len(starts)!=1:raise ValueError('ambiguous rubric placement')
    i=starts[0]
    if arm=='G':
        if parse_field('Reference: '+ref,'Reference',True)!=ref:raise ValueError('unusable committed reference')
        val=tok.encode(interface.compact(ref),add_special_tokens=False)
        j=m.index(0)
        if len(val)>128 or m[j:j+128]!=[0]*128:raise ValueError('prior slot capacity')
        x[j:j+len(val)]=val;m[j:j+len(val)]=[1]*len(val)
    repl=segment(REVISED if arm=='R' else REVISED+'\n'+CONFLICT)
    x[i:i+len(old)]=repl;m[i:i+len(old)]=[1]*len(repl)
    if len(x)+80>4096:raise ValueError('physical context overflow')
    return x,m,list(range(len(x)))
def zgate(values,n,minimum):
    if len(values)!=n:raise ValueError('incomplete Z section')
    obs=[v for v in values if v is not None]
    return len(obs)>=minimum and all(math.isfinite(z) and .5<=z<=1+1e-12 for z in obs) and math.fsum(obs)/len(obs)>=.9
def families_ok(f):
    if set(f)!={'add','subtract','gcd','remainder','interval','conjunction'}:raise ValueError('source families')
    return all(6<=v<=8 for v in f.values()) and f['interval']+f['conjunction']>=13 and sum(f[k] for k in ('add','subtract','gcd','remainder'))>=27
def paired(left,right,min_gain):
    if len(left)!=len(right) or len(left)!=48:raise ValueError('source pairing')
    b=sum(x and not y for x,y in zip(left,right));c=sum(y and not x for x,y in zip(left,right))
    return b-c>=min_gain and design.mcnemar_greater(b,c)<=.05
def regression(anchor,strict,short,near,long,cal_lower,base_lower,score_instrument):
    return score_instrument and anchor==4 and strict>=232 and short>=65 and near>=49 and long>=146 and cal_lower>-.03 and base_lower>0
def dispatch(stage,complete,*,d_instrument=True,r_instrument=True,q_signal=False,passed=False):
    if not complete:return 'INCOMPLETE'
    if stage=='D_NEW':
        if not d_instrument:return 'STOP_D_INSTRUMENT'
        if not r_instrument:return 'RUN_G_NEW' if q_signal else 'STOP_D_INSTRUMENT'
        if passed:return 'RUN_D_REGRESSION'
        return 'RUN_G_NEW' if q_signal else 'STOP_Q_OR_D_CONTENT'
    if stage=='D_REGRESSION':
        if passed:return 'REVIEW_D_ONLY'
        return 'RUN_G_NEW' if q_signal else 'STOP_D_REGRESSION'
    if stage=='G_NEW':return 'RUN_G_REGRESSION_AND_OPEN' if passed else 'STOP_G_NEW'
    if stage=='G_REGRESSION_AND_OPEN':return 'REVIEW_G_ONLY' if passed else 'STOP_G_REGRESSION_OR_OPEN'
    raise ValueError(stage)

def valid_q(text,eos):
    value=parse_field(text,'Expected',eos)
    return value if value and re.fullmatch(r'[+-]?[0-9]+|[A-Za-z]+',value) else None

def closed_metric(truth,sources,expected,score):
    """Only called after receipts are sealed. Each source is worth exactly one vote."""
    ids={v['id'] for v in truth}
    if len(ids)!=96 or set(expected)!=ids or set(score)!=ids:raise ValueError('incomplete closed package')
    by_source={}
    for v in truth:
        uid=v['id'];s=score[uid]
        if len(s)!=2:raise ValueError('two scoring directions required')
        if any(x is not None and (not math.isfinite(x) or not 0<=x<=5) for x in s):raise ValueError('invalid score')
        pred=design.winning_slot(s)
        by_source.setdefault(v['source'],[]).append((is_true(expected[uid],v['value']),pred==v['slot']))
    fam={v['source']:v['family'] for v in sources}
    if len(fam)!=48 or set(by_source)!=set(fam):raise ValueError('source identity')
    facts=Counter();joint=Counter();ranks=[];table=Counter()
    for sid in sorted(fam):
        pair=by_source[sid]
        if len(pair)!=2:raise ValueError('source multiplicity')
        q=all(x[0] for x in pair); r=all(x[1] for x in pair)
        facts[fam[sid]]+=int(q);joint[fam[sid]]+=int(q and r);ranks.append(r)
        table[f'q{int(q)}_rank{int(r)}']+=1
    return dict(facts=dict(facts),joint=dict(joint),ranks=ranks,fact_rank=dict(table))
def d_new_gate(r,d):
    return families_ok(r['joint']) and paired(r['ranks'],d['ranks'],5)
def g_new_gate(g,r,d,d_new_passed):
    primary=sum(g['ranks'])>=44 and families_ok(g['joint']) and paired(g['ranks'],d['ranks'],5)
    # Both readouts have passed instrumentation. If R missed the new objective endpoint,
    # require additional independent paired evidence against R on the same source order.
    extra=(sum(g['ranks'])>=sum(r['ranks']) if d_new_passed else paired(g['ranks'],r['ranks'],1))
    return primary and extra
def open_gate(refs):
    if len(refs)!=16:raise ValueError('all distinct historical prompt IDs required')
    return all(r is not None for r in refs) and refs.count('OPEN')>=14
