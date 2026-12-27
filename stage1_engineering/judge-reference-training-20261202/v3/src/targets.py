"""The native attempt and the eventually trained target have different denominators."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from objectives import unwrap,operands,solve
from base import *
sys.path.insert(0,str(OLD/'v2'))
from reference_v2 import read_reference,CAP
from arithmetic import connected_work,expression
from supervision import norm_line,proofs

def fallback(row):
    core=unwrap(row['question']);g,_=solve(core);a,b,_=operands(core);f=row['family']
    assert g==row['gold'] and row['split'] in ('train','dev')
    if f in ('sum','minus','product'):
        # Place value. For a single digit or an exact decade, partition the nonzero place.
        x=(b//10)*10 if b>=10 and b%10 else (b//2 or 10)
        y=b-x
        steps=[f'{b} = {x} + {y}']
        if f=='product':
            steps += [f'{a} * {x} = {a*x}',f'{a} * ({y}) = {a*y}',f'{a*x} + ({a*y}) = {g}']
        else:
            sign='+' if f=='sum' else '-';partial=a+x if f=='sum' else a-x
            steps += [f'{a} {sign} {x} = {partial}',f'{partial} {sign} ({y}) = {g}']
    elif f=='quotient':
        d,r=divmod(a,b);steps=[f'{d} * {b} = {d*b}',f'{a} - {d*b} = {r}',f'{r} < {b}']
    elif f=='inclusive':
        steps=[f'{a} - {b} = {a-b}',f'{a-b} '+('>= 0' if a>=b else '< 0'),f'Label: {g}']
    elif f=='both_even':
        steps=[f'{a} % 2 = {a%2}',f'{b} % 2 = {b%2}',f'{a%2} + {b%2} = {a%2+b%2}',f'Label: {g}']
    else:raise ValueError('not a supervised family')
    # Independent line truth check; no evaluation of public code or Python eval.
    for line in steps:
        if line.startswith('Label: '):
            assert line=='Label: '+solve(core)[0];continue
        m=re.fullmatch(r'(.+?) (>=|<|=) (.+)',line)
        x=expression(m[1])[0];y=expression(m[3])[0]
        assert {'=':x==y,'>=':x>=y,'<':x<y}[m[2]]
    assert 2<=len(steps)<=10
    return steps

def target(tok,r,ids):
    core=unwrap(r['question']);g=r['gold'];assert solve(core)[0]==g
    parsed=read_reference(tok,ids) # raises on truncated transport; never invent an EOS.
    steps=fallback(r)
    correct=parsed.status=='value' and ((g.isdecimal() and re.fullmatch(r'[+-]?[0-9]+',parsed.value) and int(g)==int(parsed.value)) or parsed.value.casefold()==g.casefold())
    if correct:
        work=tuple(map(norm_line,parsed.work))
        permitted={tuple(map(norm_line,s)) for s in [steps,*proofs(core,r['family'])]}
        if not work or work in permitted or connected_work(core,r['family'],work,g):
            state='self_work' if work else 'self_final_only'
            return state,state,list(ids)
        state='unverified_work'
    else:
        state='incorrect_final' if parsed.status in ('value','open') else 'format_or_cap'
    out=tok.encode('\n'.join([*steps,'Reference: '+g]),add_special_tokens=False)+[151645]
    p=read_reference(tok,out);assert p.status=='value' and list(p.work)==steps and p.value==g and len(out)<=CAP
    return state,'program_work',out

def disclosure(rows,attempts,tok):
    from collections import defaultdict,Counter
    if len(rows)!=240 or {r['id'] for r in rows}!=set(attempts) or any(r['split']!='train' for r in rows):
        raise ValueError('INCOMPLETE objective inventory')
    groups=defaultdict(Counter);records=[]
    for r in rows:
        ids=attempts[r['id']];parsed=read_reference(tok,ids);reason,source,target_ids=target(tok,r,ids)
        records.append(dict(id=r['id'],native=h(json.dumps(ids)),target=h(json.dumps(target_ids)),input_question_sha=h(r['question']),attempt_class=reason,native_status=parsed.status,native_reason=parsed.reason,target_class=source))
        for k in ('all',r['family'],f"{r['family']}/{r['width']}",f"{r['family']}/{r['width']}/{r['style']}"):
            counts=groups[k];counts['attempts']+=1;counts[reason]+=1
            counts['readable_value']+=int(parsed.status=='value')
            counts['native_correct_final']+=int(reason in ('self_work','self_final_only','unverified_work'))
            if source=='program_work':counts[source]+=1
    for counts in groups.values():
        for k in ('self_work','self_final_only','unverified_work','incorrect_final','format_or_cap','program_work'):counts.setdefault(k,0)
        assert counts['program_work']==sum(counts[k] for k in ('unverified_work','incorrect_final','format_or_cap'))
        assert counts['attempts']==sum(counts[k] for k in ('self_work','self_final_only','program_work'))
    return dict(groups=groups,rows=records,mixed_cold_start=groups['all']['program_work']>0)
