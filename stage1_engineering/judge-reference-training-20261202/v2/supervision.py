"""Offline, source-grounded work verifier for the six frozen training families."""
from dataclasses import dataclass
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reference_v2 import CAP,read_reference
from arithmetic import connected_work
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from solve import solve

def norm_line(line):
    # Normalize only a verification copy, never the CE target. Spaces between numeric
    # characters are not removed (e.g. "1 0" must not become "10").
    s=line.strip().replace('×','*').replace('−','-').replace('÷','/').replace('≥','>=')
    s=re.sub(r'[ \t]*([*=+/%\-]|>=|<)[ \t]*',r'\1',s)
    return re.sub(r'[ \t]+',' ',s)

def proofs(question,family):
    gold,canonical=solve(question)
    if not canonical:
        raise ValueError('unregistered supervised family')
    yield (canonical,)
    x,y=map(int,re.findall(r'[0-9]+',question))
    if 'The threshold is' in question or 'Pack as many bundles' in question:
        x,y=y,x
    if family in ('sum','minus','product'):
        op={'sum':'+','minus':'-','product':'*'}[family]
        # Exact decimal decomposition, including subtraction with a borrow and
        # two partial products. Each line is instantiated from the displayed operands.
        tens,ones=(y//10)*10,y%10
        if tens and ones:
            split=f'{y} = {tens} + {ones}'
            if family=='product':
                partial=x*tens;right=x*ones
                steps=(f'{x} * {tens} = {partial}',f'{x} * {ones} = {right}',f'{partial} + {right} = {partial+right}')
                assert str(partial+right)==gold
            else:
                sign=1 if family=='sum' else -1
                partial=x+sign*tens;final=partial+sign*ones
                steps=(f'{x} {op} {tens} = {partial}',f'{partial} {op} {ones} = {final}')
                assert str(final)==gold
            yield steps
            yield (split,*steps)
        if family=='product' and 2<=y<=10:
            yield tuple(f'{i*x} + {x} = {(i+1)*x}' for i in range(y))
        if family in ('sum','product'):
            yield (f'{y} {op} {x} = {gold}',)
    elif family=='quotient':
        n,rem=divmod(x,y)
        assert n==int(gold) and 0<=rem<y
        yield (f'{n} * {y} = {n*y}',f'{x} - {n*y} = {rem}',f'{rem} < {y}')
        yield (f'{x} // {y} = {n}',)
    elif family=='inclusive':
        assert gold==('Amber' if x>=y else 'Slate')
        yield (canonical, f'Label: {gold}')
    elif family=='both_even':
        parity=lambda z:'odd' if z%2 else 'even'
        assert gold==('Amber' if x%2==0 and y%2==0 else 'Slate')
        lines=(f'{x} is {parity(x)}.',f'{y} is {parity(y)}.')
        yield lines
        yield (*lines,f'Label: {gold}')
        yield (f'{x} % 2 = {x%2}',f'{y} % 2 = {y%2}',canonical)
    else:
        raise ValueError('unregistered training family')

@dataclass(frozen=True)
class Target:
    origin: str
    reason: str
    native_ids: tuple
    work_lines: int
    original_status: str

def select_target(tok,row,original_ids):
    if row['split'] not in ('train','dev'):
        raise ValueError('held-out source in supervised selection')
    gold,canonical=solve(row['question'])
    if gold!=row['gold']:
        raise ValueError('source vs independent text solver')
    allowed={tuple(map(norm_line,seq)) for seq in proofs(row['question'],row['family'])}
    def matches(v):
        if v.status!='value':return False
        if gold.isdecimal():
            return re.fullmatch(r'[+-]?[0-9]+',v.value) is not None and int(v.value)==int(gold)
        return v.value.casefold()==gold.casefold()
    ref=read_reference(tok,original_ids)
    if matches(ref):
        lines=tuple(map(norm_line,ref.work))
        if not lines or lines in allowed or connected_work(row['question'],row['family'],lines,gold):
            return Target('self_work' if lines else 'self_final_only','verified',tuple(original_ids),len(lines),ref.status)
        reason='unverified_work'
    else:
        reason='incorrect_final' if ref.status=='value' else ref.reason
    # One predetermined fallback for precisely this source; all-or-nothing replacement.
    body=canonical+'\nReference: '+gold
    ids=tok.encode(body,add_special_tokens=False)+[151645]
    fallback=read_reference(tok,ids)
    assert matches(fallback) and tuple(map(norm_line,fallback.work)) in allowed and len(ids)<=CAP
    return Target('program_work',reason,tuple(ids),len(fallback.work),ref.status)

def provenance(rows, attempts, tok):
    """Auditor: reproduce every native target without trusting a worker's source tag."""
    from collections import Counter, defaultdict
    import hashlib,json
    manifest={r['id']:r for r in rows}
    if len(rows)!=240 or len(manifest)!=240 or set(attempts)!=set(manifest) or any(r['split']!='train' for r in rows):
        raise ValueError('incomplete or misjoined objective training inventory')
    def signature(ids):
        return hashlib.sha256(json.dumps(list(ids),separators=(',',':')).encode()).hexdigest()
    groups=defaultdict(Counter);details={}
    for uid,r in sorted(manifest.items()):
        raw=attempts[uid]
        target=select_target(tok,r,raw)
        details[uid]=dict(native_output_sha256=signature(raw),native_target_sha256=signature(target.native_ids),
                          original_parse=target.original_status,origin=target.origin,reason=target.reason,
                          emitted_steps=len(raw),target_steps=len(target.native_ids),verified_work_lines=target.work_lines)
        for name in ('all',r['family'],f"{r['family']}/width-{r['width']}"):
            c=groups[name]
            c['attempts']+=1
            c[target.origin]+=1
            c['native_value']+=target.original_status=='value'
            c['native_final_true']+=target.origin.startswith('self_') or target.reason=='unverified_work'
            c['reason/'+target.reason]+=1
    for c in groups.values():
        for k in ('self_work','self_final_only','program_work'):c.setdefault(k,0)
        assert sum(c[k] for k in ('self_work','self_final_only','program_work'))==c['attempts']
        c['native_yield_numerator']=c['self_work']+c['self_final_only']
        c['native_yield_denominator']=c['attempts']
    return dict(groups=dict(groups),details=details)
