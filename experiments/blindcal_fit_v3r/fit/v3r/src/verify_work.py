"""Accept only a complete native proof; never repair or regenerate its text.

Truth is independently derived from the question by the signed D1 reader, not inferred
from either candidate. The grammar admits equivalent operations and faithful aliases,
without evaluating model-provided code. Every nonblank byte of work must be covered.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import re,itertools
import truth,solver,layout
def equiv_add(av,bv,v,s):
    return s in {p+'='+str(v) for a in av for b in bv for p in (f'{a}+{b}',f'{b}+{a}')}
def aliases(t,s):
    mapping=dict(current=str(t['x']),baseline=str(t['b']))
    parses=re.split('[;,]',s)
    ex=parses[-1]
    given={}
    for token in parses[:-1]:
        m=re.fullmatch(r'([a-z]+)[:=]([0-9]+)',token)
        if not m or m[1] in given or mapping.get(m[1])!=m[2]:return False
        given[m[1]]=m[2]
    av=['current',mapping['current']];bv=['baseline',mapping['baseline']]
    return equiv_add(av,bv,t['value'],ex)
def values_list(s):
    if len(s)>=2 and (s[0],s[-1]) in (('[',']'),('{','}')):
        s=s[1:-1]
    parts=s.split(',')
    if any(not re.fullmatch(r'[a-z]+',v)for v in parts):return []
    return sorted(parts)
def object_work(t,z):
    if t['kind']=='schema':
        fullkeys=t['fields']
        if len(z)!=1:return False
        p=re.sub(r'^(?:keys|actualkeys|keyset)[:=]','',z[0])
        return values_list(p)==fullkeys
    # The optional key list and the optional named batch assignment have to be complete and exact.
    if z and re.match(r'^(?:actualkeys|keys|keyset)[:=]',z[0]):
        if values_list(re.split(r'[:=]',z[0],maxsplit=1)[1])!=['batch','filter','intake','outlet']:return False
        z=z[1:]
    states=t['states']
    bind=solver.assignments(';'.join(z).replace(',', ';').split(';'))
    return bool(bind)and (bind==states or bind==dict(**states,batch=str(t['context'])))
def test_condition(x,expr,b,mode):
    # At equal values neither orientation can change equality, but a weak inequality
    # must still settle the precise branch. No ambiguous "is True/False" annotations.
    if not re.fullmatch(r'\d+(?:>=|<=|==|!=|>|<|=)\d+',expr):return False
    if x==b:
        return expr in (f'{x}={b}',f'{x}=={b}')
    return solver.cmp_bound(expr,x,b,mode)
def rule(t,items):
    if len(items)<2:return 'missing_branch'
    y=items[-1];v=t['branch']
    if y not in (('yes','true',t['first'].lower())if v else ('no','false',t['second'].lower())):return 'wrong_branch'
    a=items[:-1]
    if t['kind']in ('schema','consensus'):
        return 'ok' if object_work(t,a)else 'bad_keys_or_states'
    x,b=t['x'],t['b']
    if t['kind']=='band':
        c=t['c']
        if len(a)==1:
            m=re.fullmatch(r'(\d+)(<=|<|>=|>)(\d+)(<=|<|>=|>)(\d+)',a[0])
            if m and int(m[3])==x:a=[m[1]+m[2]+m[3],m[3]+m[4]+m[5]]
        if len(a)!=2:return 'bound_count'
        return 'ok' if any(test_condition(x,p,b,'>=') and test_condition(x,q,c,'<=') for p,q in itertools.permutations(a))else 'weak_or_wrong_bound'
    label=t['kind']
    states={'seal':t['state']}if label=='both'else{'hold':t['state']}if label=='priority'else{'pump':t['pump'],'interlock':t['interlock']}
    rest=','.join(a).split(',')
    tests=[p for p in rest if test_condition(x,p,b,'>')]
    if len(tests)!=1:return 'predicate_operand'
    rest.remove(tests[0])
    return 'ok'if solver.assignments(rest)==states else 'switch'
def link_proof(t,items):
    # Both queried exhibits must be traceable. No accepting the total in isolation.
    x,y,b,v=t['x'],t['y'],t['b'],int(t['value'])
    z=items[:]
    maps=[]
    while z and re.match('[a-z]',z[0])and not z[0].startswith('total='):
        maps.extend(z.pop(0).split(','))
    if len(maps)!=2 or not z:return False
    req=[]
    for (label,shelf),a in zip(t['links'].items(),(x,y)):
        label=label.lower();shelf=shelf.lower()
        req.append({f'{label}={shelf}={a}',f'{shelf}={a}',f'{label}={a}',f'{label}:{shelf}={a}'})
    if not any(a in req[0] and b0 in req[1]for a,b0 in itertools.permutations(maps)):return False
    z[0]=z[0].removeprefix('total=')
    return ';'.join(z) in solver.compound(solver.plus(x,y),x+y,f'{x+y}-{b}',{f'{x+y}-{b}'},lambda p:{f'{p}-{b}'},v)
def studio(t,z):
    x,y,n,b,q,r,v=[int(t[k]) for k in ('x','y','n','b','quotient','rem','value')]
    assert n==x+y and n==b*q+r and 0<=r<b and v==q+(r!=0)+2
    if len(z)<3 or z[0].removeprefix('total=') not in solver.sums(x,y):return 'total'
    div={f'{n}={term}+{r}' for term in solver.prod(q,b)}
    div|={f'{term}+{r}={n}' for term in solver.prod(q,b)}
    div|={f'{n}/{b}={q}r{r}',f'{n}/{b}={q}remainder{r}'}
    if z[1] not in div:return 'quotient_or_remainder'
    c=q+int(r>0)
    round0={f'{q}+{int(r>0)}={c}',f'ceil({n}/{b})={c}',f'roundup={c}',f'bags={c}',f'ceil={c}',f'ceiling={c}'}
    final=solver.sums(c,2)
    allow=solver.eqs([round0,final])|{f'{q}+{int(r>0)}+2={v}'}
    if not r:allow|=final
    return 'ok'if ';'.join(z[2:])in allow else 'round_or_extra'
def process(t,work):
    if not work or len(work)>2048:return 'no_work_or_too_long'
    raw=work.translate(str.maketrans({'×':'*','÷':'/','−':'-','≥':'≥','≤':'≤','≠':'≠'})).replace('≥','>=').replace('≤','<=').replace('≠','!=')
    if not raw.isascii()or '\r'in raw or '\n'in raw or re.search(r'\d\s+\d',raw):return 'ambiguous_token'
    # Quoted keys cannot conceal arbitrary extra text.
    if t['kind']in ('schema','consensus'):
        raw=re.sub(r"""(["'])([A-Za-z]+)\1""",r'\2',raw)
    if '"'in raw or "'" in raw:return 'quoted_text'
    raw=re.sub(r'(?<=\d)\s*[xX](?=\s*\d)','*',raw.strip())
    raw=re.sub(r'[ \t]','',raw).removesuffix('.').lower()
    if work.rstrip(' 	').endswith(';'):raw=raw.removesuffix(';')
    z=raw.split(';')
    if any(not e for e in z):return 'empty_step'
    if 'branch' in t:return rule(t,z)
    if t['kind']=='column':return 'ok'if aliases(t,raw)else 'field_binding_or_sum'
    if t['kind']=='gallery':return 'ok'if link_proof(t,z)else 'mapping_or_total'
    if t['kind']=='studio':return studio(t,z)
    # Integer expressions, exact product, count and carry steps only.
    return solver.mathwork(t,z)
def verify_text(q,text,eos,marker):
    if not eos:return 'no_eos'
    if marker.get('kind')!='Reference' or marker.get('reason')!='ok' or not marker['eos']:return 'no_reference'
    if not 1<=len(marker['ids'])<=128:return 'marker_position'
    # Exactly one work row and one terminal conclusion. Do not accept even a correct
    # value in a malformed line or any unaccounted extra text.
    m=re.fullmatch(r'[ \t]*Work:[ \t]*([^\r\n]+)\n[ \t]*Reference:[ \t]*([A-Za-z0-9]+)[ \t]*\n?',text)
    if not m:return 'bad_structure'
    t=truth.parse(q)
    if m[2]!=t['value']or marker.get('value','').strip()!=m[2]:return 'wrong_final'
    return process(t,m[1])
def verify_trace(ui,q,tokens):
    seq=list(tokens)
    if not seq or len(seq)>256 or seq[-1] not in END or any(v in ui.special for v in seq[:-1]):return 'invalid_ids'
    text=ui.decode(seq[:-1]);marker=layout.terminal(ui,seq)
    return verify_text(q,text,True,marker)
