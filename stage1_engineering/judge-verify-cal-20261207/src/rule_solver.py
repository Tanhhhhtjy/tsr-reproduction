"""Parser B recovers predicates and candidate claims exclusively from rendered strings."""
import json
import re
from types import FunctionType
from second import judge as read_candidate
LABEL=r'([A-Z][a-z]{3,4})'
def check_pair(a,b):
    from rule_families import BANK
    if a==b or len(a)!=len(b) or a not in BANK[len(a)-4] or b not in BANK[len(a)-4]:raise ValueError("label grammar / split")
def parse(q):
    if q.startswith('A regulator '):
        m=re.fullmatch(rf'A regulator issues {LABEL} when the reading stays within the band from (\d+) to (\d+) inclusive, and {LABEL} outside that band\. Reading: (\d+)\. Which tag applies\?',q)
        if not m:raise ValueError("band grammar")
        A,lo,hi,B,x=m.groups();b,c,n=map(int,(lo,hi,x));check_pair(A,B)
        if not b<c:raise ValueError("inverted bounds")
        value=B if n<b or n>c else A
        return value,b,'band',f'The accepted band runs from {b} through {c}, spanning {c-b} units above {b}.'
    if q.startswith('A controller '):
        m=re.fullmatch(rf'A controller issues {LABEL} when the reading exceeds (\d+) or the pump is on, unless both occur together while the interlock is armed \(which forces {LABEL}\)\. Otherwise issue {LABEL}\. Reading: (\d+)\. Pump: (on|off)\. Interlock: (armed|bypassed)\. Which tag applies\?',q)
        if not m:raise ValueError("mutex grammar")
        A,lo,B,fall,x,pump,lock=m.groups();b=int(lo);n=int(x);check_pair(A,B)
        if fall!=B:raise ValueError('printed fallbacks disagree')
        state=(n>b,pump=='on',lock=='armed')
        block=state in {(False,False,False),(False,False,True),(True,True,True)}
        work=[]
        if pump=='on' and lock=='armed':work.append(f'The pump is on and the interlock is armed; crossing {b} activates the dual-run block.')
        if pump=='off' and lock=='armed':work.append(f'The pump is off while the interlock is armed; only the comparison against {b} remains.')
        if n>b and lock=='armed':work.append(f'The recorded reading of {n} exceeds {b} while the interlock is armed.')
        if n>b and pump=='on':work.append(f'The recorded reading of {n} exceeds {b} while the auxiliary pump is on.')
        return B if block else A,b,'unless_mutex',work
    m=re.fullmatch(rf'For the JSON status record below, assign {LABEL} only when intake, filter and outlet all share the exact same state; assign {LABEL} on any split state\. Record: (\{{[^{{}}]*\}})\. Which tag applies\?',q)
    if not m:raise ValueError('consensus grammar')
    A,B,raw=m.groups();check_pair(A,B)
    pairs=json.loads(raw,object_pairs_hook=list);obj=dict(pairs);channels=['intake','filter','outlet']
    if len(pairs)!=4 or set(obj)!={'batch',*channels} or type(obj['batch'])!=int or any(obj[n] not in ('open','shut') for n in channels):raise ValueError("status keys")
    b=obj['batch'];accepted=[]
    for flip in channels:
        f,g=[n for n in channels if n!=flip]
        if obj[f]==obj[g]:accepted.append(f'In record {b}, {f} and {g} are both "{obj[f]}"; {flip} must match them to avoid a split.')
    return A if obj['intake']==obj['filter']==obj['outlet'] else B,b,'consensus',accepted

verify_new=FunctionType(read_candidate.__code__,dict(read_candidate.__globals__,inspect_question=parse))
