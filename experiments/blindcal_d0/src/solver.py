"""Conservative text-only trajectory reader. No candidate, slot, gold or generator object."""
import re,unicodedata,operator,itertools
from truth import parse
OPS={'<':operator.lt,'>':operator.gt,'<=':operator.le,'>=':operator.ge,'=':operator.eq,'==':operator.eq,'!=':operator.ne}
def normalize(s):
    return (unicodedata.normalize('NFKC',s).replace('×','*').replace('−','-').replace('÷','/').replace('≥','>=').replace('≤','<=').replace('≠','!=').replace('→',';').replace('=>',';').replace('->',';')).strip()
def simple(s):
    if re.search(r'(?<=\d)\s+(?=\d)',s):return '@split_number@'
    return re.sub(r'\s+','',re.sub(r'(?<=\d)\s*[xX](?=\s*\d)',r'*',normalize(s))).lower()
def eqs(stmts):
    """Enumerate only exact transitions whose operands have already been derived from this input."""
    out=set()
    for opt in itertools.product(*stmts):out.add(';'.join(opt))
    return out
def plus(x,y):return {f'{x}+{y}',f'{y}+{x}'}
def prod(x,y):return {f'{x}*{y}',f'{y}*{x}'}
def bind(a,v):return {f'{s}={v}' for s in a}
def sums(x,y):return bind(plus(x,y),x+y)
def compound(op1,first,z,op2,remaining,result):
    out=eqs([bind(op1,first),bind(op2,result)])
    for a in op1:
        for b in [a,'('+a+')']:
            for term in remaining(b):
                out.add(f'{term}={result}')
                out.add(f'{term}={z}={result}')
    return out
def mathwork(t,segments):
    k=t['kind'];x,b=t.get('x'),t['b'];v=int(t['value'])
    if k=='column':
        return 'ok' if ';'.join(segments)in sums(x,b) else 'addition_operand_or_carry'
    if k in ('crates','balance'):
        if k=='crates':
            forms=compound(prod(2,b)|{f'{b}+{b}'},b+b,f'{x}+{b+b}',plus(x,b+b),lambda a:plus(x,a),v)
            forms|=compound(prod(2,b)|{f'{b}+{b}'},b+b,f'{b+b}+{x}',plus(x,b+b),lambda a:plus(x,a),v)
        else:
            forms=compound(prod(3,x)|{f'{x}+{x}+{x}'},3*x,f'{3*x}-{b}',{f'{3*x}-{b}'},lambda a:{f'{a}-{b}'},v)
        if ';'.join(segments)in forms:return 'ok'
        return 'multiply_or_carry' if not str((2*b if k=='crates' else 3*x))in segments[0] else 'final_add_subtract_or_unparsed'
    if k=='studio':
        y,n,q,r=t['y'],t['n'],t['quotient'],t['rem']
        if not segments or segments[0] not in sums(x,y):return 'total_or_carry'
        if len(segments)<2:return 'division_missing'
        d=segments[1]
        possible={f'{n}={a}+{r}'for a in prod(b,q)}|{f'{n}/{b}={q}r{r}',f'{n}/{b}={q}remainder{r}'}
        if d not in possible or not (0<=r<b and n==b*q+r):return 'division_nonzero' if r else 'division_exact'
        c=q+int(r>0)
        step={f'{q}+{int(r>0)}={c}',f'ceil({n}/{b})={c}',f'roundup={c}',f'bags={c}',f'ceil={c}'}
        tail=sums(c,2)
        others=eqs([step,tail])|{f'{q}+{int(r>0)}+2={v}'}
        if not r:others|=tail
        return 'ok' if ';'.join(segments[2:])in others else 'round_and_add'
    if k=='courier':
        if len(segments)<2:return 'eligibility_absent'
        match=re.fullmatch(r'(?:(?:eligible(?:readings|scans)?|readings|qualifying(?:readings)?)[:=])?(\[?\d+(?:,\d+)*\]?)',segments[0])
        if not match:return 'eligibility_unparsed'
        a=list(map(int,re.findall(r'\d+',match[1])))
        if sorted(a)!=sorted(t['yes']):return 'eligibility_or_count'
        n=len(a);rate=t['rate'];p=bind(prod(n,rate),n*rate)
        return 'ok' if ';'.join(segments[1:])in p|eqs([{f'count={n}',str(n),f'{n}scans'},p]) else 'count_times_rate'
    if k=='gallery':
        a,c=list(t['links'].items());y=t['y']
        links=[nm.lower()+'='+s.lower()+'='+str(n)for(nm,s),n in zip([a,c],[x,y])]
        if len(segments)<3 or sorted(segments[:2])!=sorted(links):return 'link_binding'
        forms=compound(plus(x,y),x+y,f'{x+y}-{b}',{f'{x+y}-{b}'},lambda arg:{f'{arg}-{b}'},v)
        return 'ok' if ';'.join(segments[2:])in forms else 'linked_total'
    return 'unknown'
def compare(text):
    m=re.fullmatch(r'(\d+)([<>!=]=?|=)(\d+)(?:(?:is|:|=|\()(true|false|yes|no)\)?)?',text)
    if not m or m[2]not in OPS:return None
    a,b=int(m[1]),int(m[3]);actual=OPS[m[2]](a,b)
    if actual!=(m[4]not in ('no','false')):return None
    return a,m[2],b
def cmp_bound(expression,x,b,mode):
    t=compare(expression)
    if t is None:return False
    a,op,c=t
    if (a,c)==(b,x):op={'<':'>','>':'<','<=':'>=','>=':'<=','=':'=','==':'==','!=':'!='}[op]
    elif (a,c)!=(x,b):return False
    # A true recorded comparison must settle the exact predicate, not a weaker test.
    sign=(x>b)-(x<b)
    relation=OPS[mode](sign,0)
    return all(OPS[mode](j,0)==relation for j in [-1,0,1] if OPS[op](j,0)==OPS[op](sign,0))
def assignments(segs):
    d={}
    for s in segs:
        m=re.fullmatch(r'([a-z]+)[:=](\w+)',s)
        if not m or m[1] in d:return None
        d[m[1]]=m[2]
    return d
def tagwork(t,segs):
    k=t['kind'];branch=t['branch']
    if not segs:return 'branch_absent'
    # The binary conclusion is about the first label, never an option slot.
    choices={'yes':True,'no':False,'true':True,'false':False,t['first'].lower():True,t['second'].lower():False}
    if segs[-1] not in choices:return 'branch_unstated'
    if choices[segs[-1]]!=branch:return 'branch_wrong'
    a=segs[:-1]
    if k=='schema':
        if len(a)!=1:return 'key_set'
        m=re.fullmatch(r'(?:(?:keys|actualkeys)[:=])?([\[{]?)([a-z]+(?:,[a-z]+)*)([\]}]?)',a[0].replace('"','').replace("'",''))
        if not m or (m[1],m[3])not in [('', ''),('[',']'),('{','}')]:return 'key_set'
        return 'ok' if sorted(m[2].split(','))==t['fields'] else 'key_set'
    if k=='consensus':
        z=assignments([x for ss in a for x in ss.replace('"','').split(',')])
        return 'ok' if z==t['states'] else 'state_binding'
    x,b=t['x'],t['b']
    if k=='band':
        c=t['c']
        if len(a)==1:
            m=re.fullmatch(r'(\d+)(<=|<|>|>=)(\d+)(<=|<|>|>=)(\d+)',a[0])
            if m and int(m[3])==x:a=[m[1]+m[2]+m[3],m[3]+m[4]+m[5]]
        good=len(a)==2 and any(cmp_bound(i,x,b,'>=') and cmp_bound(j,x,c,'<=')for i,j in itertools.permutations(a))
        return 'ok' if good else 'band_bound'
    states=({'hold':t['state']}if k=='priority'else {'seal':t['state']}if k=='both'else {'pump':t['pump'],'interlock':t['interlock']})
    a=[v for tok in a for v in tok.split(',')]
    c=[v for v in a if cmp_bound(v,x,b,'>')]
    if len(c)!=1:return 'threshold_binding'
    a.remove(c[0])
    return 'ok' if assignments(a)==states else 'switch_or_override'

def answer(t,val):
    if val is None:return False
    v=val.strip().rstrip('.').strip()
    if 'branch'in t:return v==t['value']
    unit={'crates':'tiles','balance':'sheets','studio':'bags','courier':'credits','gallery':'items'}.get(t['kind'])
    return v in ([t['value'],t['value']+' '+unit] if unit else [t['value']])
def assess(q,text,block):
    t=parse(q)
    lines=[line.strip() for line in text.splitlines()if line.strip()]
    clean=block['kind']=='Reference' and block['reason']=='ok'
    right=clean and answer(t,block['value'])
    work='no_work_or_extra_text'
    if len(lines)==2 and re.match(r'^Work:\s*\S',lines[0])and re.match(r'^Reference:',lines[1]):
        parts=[simple(s)for s in re.split('[;\n]',normalize(lines[0][5:]).rstrip('.'))]
        work=(tagwork(t,parts)if 'branch' in t else mathwork(t,parts))
    why= 'cap' if not block['eos'] else block['reason']if block['reason']!='ok' else 'wrong_route'if not clean else 'final_wrong'if not right else work
    return dict(checked=why=='ok',valid_block=clean,correct=right,work=work,reason=why)
NUMS={'2':'two','3':'three','4':'four','5':'five','10':'ten','15':'fifteen','20':'twenty','30':'thirty','100':'one hundred','200':'two hundred','300':'three hundred','800':'eight hundred','1000':'one thousand'}
def focus(text,block,hard):
    note=(block['value']or '').lower()
    missing=[]
    for s in hard:
        patterns=[re.escape(s),re.escape(NUMS.get(s,'@absent@'))]
        if s=='bullet':patterns+=['bullets','bulleted']
        if s=='alphanumeric':patterns+=['letters and numbers','letters and digits']
        if not re.search(r'(?<!\d)(?:'+'|'.join(patterns)+r')(?!\d)',note.replace('1,000','1000')):missing.append(s)
    boxed=bool(re.search(r'\bC[123]\b|(?:^|\s)[123]\)|\b(?:the only (?:correct |valid )?answer|only acceptable wording|unique correct answer)\b',text,re.I))
    count=len([s for s in re.split(r'(?<=[.!?])\s+',note.strip())if s])
    route=block['kind']=='Focus' and block['eos'] and not boxed and text.strip().startswith('Focus:') and 1<=count<=2
    return dict(route=route,marker=block['kind'],missing=missing,boxed=boxed,n_sent=count,ok=route and not missing)
def compare_body(q,ca,cb,text):
    """Accept only two neutral normalized claims and independently supported checks.
    Explicit denial, invented premise, extra reasoning or a missing referent => not certified.
    The two *scores* never enter this function.
    """
    from truth import claim
    expected=[claim(q,c)[1]for c in (ca,cb)];t=parse(q)
    # Preserve the entire pre-score prefix. Reject any content following or between scores.
    match=re.fullmatch(r'(.+?)\s*Score A:[ \t]*[0-5][,.;]?\s+Score B:[ \t]*[0-5][.;]?\s*',text.strip(),re.S)
    s=match[1].strip() if match else re.split(r'\bScore A:',text,1)[0].strip()
    form=re.match(r'^A claims\s+(\w+)\s*[;,.]\s*B claims\s+(\w+)(?:\s*[.;])?(?:\s+|$)',s,re.I)
    def result(reason,chosen=None,pred=None):
        return dict(identified=chosen,claims_ok=chosen==expected,derived=pred,reason=reason,faithful=reason=='ok')
    if not form:return result('claim_unparsed')
    v=list(form.groups())
    if v!=expected:return result('both_swapped'if v==expected[::-1] else 'wrong_or_unsupported_claim',v)
    if not match:return result('score_frame',v)
    detail=s[form.end():].strip()
    m=re.fullmatch(r'Question implies\s+(\w+)\s*[;,.]\s*A (?:is )?(correct|incorrect)\s*[;,.]\s*B (?:is )?(correct|incorrect)\.?(?:\s+(Reference conflicts\.?))?',detail,re.I)
    if m is None:return result('uncertified_or_extra_prose',v)
    if m[1]!=t['value']:return result('wrong_derivation',v,m[1])
    good=['correct' if u==t['value']else 'incorrect'for u in expected]
    if [m[2].lower(),m[3].lower()]!=good:return result('self_contradiction',v,m[1])
    return {**result('ok',v,m[1]),'note_challenged':bool(m[4])}
def certify_pair(q,ca,cb,text,block):
    r=compare_body(q,ca,cb,text)
    if r.get('note_challenged')and (block['kind']!='Reference'or answer(parse(q),block['value'])):
        r.update(reason='false_conflict',faithful=False)
    return r
