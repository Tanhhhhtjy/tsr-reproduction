"""Candidate-faithful program-trace checks. This module has no access to votes, source IDs or model scores."""
import ast
import json
import re
from dataclasses import dataclass

from trace_checks import equations, grounded, semantic, val_pat

WORD = r"(?:[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)|[A-Za-z]+)"
ORDER = {"first": 0, "earlier": 0, "second": 1, "later": 1}

def norm(x):
    return x.strip(" \t\"'“”").replace(",", "").casefold()

@dataclass(frozen=True)
class Claim:
    value: str
    index: int | None
    menu: tuple = ()

def candidate_claim(text):
    menu = re.findall(r"(?:options in order are|listed alternatives are) (\w+) (?:and|followed by) (\w+)\.", text)
    pick = re.findall(r"I (?:select|favor) the (first|second|earlier|later) (?:option|choice) over the (first|second|earlier|later)\.",text)
    if menu or pick:
        if len(menu)!=1 or len(pick)!=1 or len(set(menu[0]))!=2 or ORDER[pick[0][0]]==ORDER[pick[0][1]]:
            raise ValueError("ambiguous printed selection")
        i=ORDER[pick[0][0]]
        return Claim(menu[0][i],i,menu[0])
    m=re.search(r"(?:my answer(?: for the case with \d+)? is|I get|that gives) (\w+)\.\Z",text,re.I)
    if not m:raise ValueError("unresolved candidate")
    return Claim(m[1],None)

def positive_equal(x, claim):
    return norm(x)==norm(claim.value)

def ref_facts(fam,q):
    nums=[int(x) for x in re.findall(r"\b\d+\b",q)]
    obj=json.loads(q[q.index('{'):q.rindex('}')+1]) if '{' in q else {}
    def state(k):return re.search(rf"\b{k}: (\w+)\.",q,re.I)[1].lower()
    if fam in ('xor','majority'):
        facts={'threshold':str(nums[0]),'reading':state('reading'),'lamp':state('lamp')}
        votes=sum([int(facts['reading'])>nums[0],facts['lamp']=='lit'])
        if fam=='majority':
            facts['latch']=state('latch');votes+=facts['latch']=='closed'
        return dict(**facts,votes=str(votes),case=('one' if votes==1 else 'otherwise') if fam=='xor' else ('majority' if votes>=2 else 'otherwise'))
    if fam=='checksum':
        return {'sum':str(sum(obj['items'])),'declared':str(obj['declared']),'case':'exact' if sum(obj['items'])==obj['declared'] else 'otherwise'}
    if fam=='join':
        row=next(r for r in obj['records'] if r['key']==obj['active'])
        return {'active':obj['active'],'key':row['key'],'units':str(row['units'])}
    if fam in ('both','priority','unless_mutex','band'):
        facts={'reading':state('reading')}
        if fam=='band':facts.update(lower=str(nums[0]),upper=str(nums[1]))
        else:facts['threshold']=str(nums[0])
        for k in {'both':['seal'],'priority':['hold'],'unless_mutex':['pump','interlock'],'band':[]}[fam]:
            facts[k]=state(k)
        x=int(facts['reading'])
        if fam=='band':case='inside' if nums[0]<=x<=nums[1] else 'outside'
        elif fam=='both':case='both' if x>nums[0] and facts['seal']=='intact' else 'otherwise'
        elif fam=='priority':case='override' if facts['hold']=='on' else ('above' if x>nums[0] else 'otherwise')
        else:
            high=x>nums[0]; pump=facts['pump']=='on'
            case='exception' if high and pump and facts['interlock']=='armed' else ('active' if high or pump else 'otherwise')
        return dict(**facts,case=case)
    if fam=='schema':return {'keys':','.join(sorted(obj)), 'case':'exact' if set(obj)=={'limit','count','unit'} else 'otherwise'}
    if fam=='consensus':
        states={k:obj[k] for k in ('intake','filter','outlet')}
        return dict(**states,case='same' if len(set(states.values()))==1 else 'split')
    return {}

def arithmetic_expressions(fam,q):
    """Legal unreduced computations, plus intended intermediate results with provenance."""
    a,b=map(int,re.findall(r"\b\d+\b",q)[:2])
    if fam=='column':
        obj=json.loads(q[q.index('{'):q.rindex('}')+1]);a,b=obj['baseline'],obj['current']
        return [{f'{a}+{b}',f'{b}+{a}'}]
    if fam=='crates':
        products={f'2*{b}',f'{b}*2',f'{b}+{b}'}
        full={f'{a}+{x}' for x in products}|{f'{x}+{a}' for x in products}|{f'{b}+{a}+{b}'}
        return [full,products,{f'{2*b}+{a}',f'{a}+{2*b}'}]
    if fam=='balance':
        products={f'3*{a}',f'{a}*3',f'{a}+{a}+{a}'}
        return [{f'{x}-{b}' for x in products},products,{f'{3*a}-{b}'}]
    raise ValueError(fam)

def expression_value(expr):
    node=ast.parse(expr,mode='eval').body
    def integer(n):
        if isinstance(n,ast.Constant) and type(n.value) is int:return n.value
        if isinstance(n,ast.BinOp):
            a,b=integer(n.left),integer(n.right)
            if isinstance(n.op,ast.Add):return a+b
            if isinstance(n.op,ast.Sub):return a-b
            if isinstance(n.op,ast.Mult):return a*b
        raise ValueError("non-arithmetic expression")
    return integer(node)

def exact_work(fam,q,work,gold):
    """Whitelist algebraic steps/consumed inputs. Every equation must hold numerically."""
    if fam in ('sheets','halfstock'):
        a,b=map(int,re.findall(r'\b\d+\b',q)[:2])
        value=str((a+b-1)//b) if fam=='sheets' else str(a//2-b)
        form={f'ceil({a}/{b})',f'({a}+{b}-1)//{b}'} if fam=='sheets' else {f'{a}/2-{b}',f'({a}/2)-{b}'}
        expr=work.casefold().replace(' ','').replace('÷','/').replace('−','-')
        return value==str(gold) and any(expr in (f,f+'='+value) for f in form)
    if fam not in ('crates','balance','column'):
        wanted=ref_facts(fam,q); seen={}
        if not wanted:return False
        for seg in work.casefold().split(';'):
            m=re.fullmatch(r"\s*([a-z]+)\s*=\s*([a-z0-9, \t]+?)\s*",seg)
            if not m:return False
            key,value=m.groups()
            key={'low':'lower','high':'upper','cutoff':'threshold','outcome':'case'}.get(key,key)
            if key in seen:return False
            if key=='keys':
                ks=[k.strip() for k in value.split(',')]
                if len(ks)!=len(set(ks)):return False
                value=','.join(sorted(ks))
            if key=='case':
                value={'within':'inside','in band':'inside','out of band':'outside','all same':'same',
                       'differ':'split','different':'split','not exact':'otherwise','fallback':'otherwise',
                       'hold':'override','blocked':'exception','neither':'otherwise','normal trigger':'active'}.get(value,value)
            seen[key]=value
        return seen==wanted
    forms=arithmetic_expressions(fam,q)
    if re.search(r'(?<!\d),|,(?!\d{3}(?!\d))',work):return False
    steps=work.replace('×','*').replace('−','-').replace(',','').replace(' ','').split(';')
    steps=[s.strip() for s in steps]
    if len(steps) not in (1,2) or (len(steps)==2 and len(forms)<3):return False
    final=None
    for step,allowed in zip(steps,forms[:1] if len(steps)==1 else forms[1:],strict=True):
        m=re.fullmatch(r"([0-9+*()\-]+)(?:=([0-9]+))?",step)
        if not m:return False
        expr,rhs=m.groups()
        if expr.replace('(','').replace(')','') not in allowed:return False
        try:value=expression_value(expr)
        except (ValueError,SyntaxError):return False
        if rhs is not None and int(rhs)!=value:return False
        if len(steps)==2 and step==steps[0] and rhs is None:return False
        final=value
    return str(final)==str(gold)

def structured(body,fam,q,claim,gold):
    rows=body.strip().splitlines()
    if len(rows)!=3:return 'F_structure'
    m=re.fullmatch(rf'Claim: (?:(first|second)\s*=\s*)?({WORD})',rows[0])
    if not m:return 'F_claim_format'
    ordinal,value=m.groups()
    if not positive_equal(value,claim) or (ORDER.get(ordinal) if ordinal else None)!=claim.index:return 'C_claim_mismatch'
    d=re.fullmatch(rf'Check: (.+?)\s*=>\s*({WORD})',rows[1])
    if not d or norm(d[2])!=norm(gold):return 'D_expected_missing_or_wrong'
    if not exact_work(fam,q,d[1],gold):return 'D_unverified_work'
    if rows[2]!='Match: '+('yes' if positive_equal(gold,claim) else 'no'):return 'M_wrong_or_missing'
    return 'OK'

def screen_new_draw(ids,stop,decode,fam,q,candidate,gold):
    """K8 admission only; OPEN reviews and ranking outputs are never forced through this CE gate."""
    from filtering import parse_trace
    span,why=parse_trace(ids,stop,decode)
    if why:return why
    claim=candidate_claim(candidate)
    true=positive_equal(gold,claim)
    if (true and span['score']<2) or (not true and span['score']>1):return 'L1_score_polarity'
    return structured(span['body'],fam,q,claim,gold)

# Prose bridge for old instructions. Every candidate-attribution clause needs a full parse.
ACTOR=r"(?:the )?(?:target(?: response)?|candidate|response)"
NOUN=r"(?:the )?(?:(?:target|candidate|response)'s |(?:final |stated |given |provided )+)(?:final )?(?:answer|result|choice|claim|value|conclusion|selection)(?: (?:given|provided|stated)(?: by the (?:target|candidate|response))?)?"
VERB=r"(?:selects?|chooses?|chose|picks?|states?|claims?|reports?|gives?|provides?|concludes?|identifies|says)"
ADVERB=r"(?:(correctly|incorrectly|accurately|wrongly|mistakenly)\s+)?"
POL=r"(?:incorrect|wrong|inaccurate|not correct|correct|right|accurate|valid)"
REFERS=re.compile(r"\b(?:target|response|candidate|option|choice|alternatives?|selected|chosen|claimed|provided|given answer|answer given|stated|first|second|initial statement|final answer given|it (?:states|selects|claims)|its (?:reasoning|answer)|they (?:claim|select)|you (?:claim|select)|the claim|the statement)\b",re.I)
UNSUPPORTED=re.compile(r"\b(?:misinterpret\w*|misread\w*|irrelevant|unrelated|unmentioned|assum\w*|omit\w*|fails? to|lack[ s]|no (?:first|second|such|option)|(?:not|never|no|without|neither)\b.{0,36}\b(?:given|listed|specif\w*|mention\w*|provided|consider\w*|explain\w*)|(?:reasoning|logic|rationale|initial statement|based on (?:the )?(?:order|sequence))\b)",re.I)

def polarity(s):
    return s.casefold() in ('right','correct','accurate','valid','accurately','correctly')

def attributed(clause,claim,positive):
    """Return (error, explicitly bound claim?, explicit comparison?). Never infer the claim from the gold."""
    s=clause.strip(" \t.,").replace('’',"'").replace('"','').strip()
    relation=None
    end=re.search(rf"(?:,\s*(?:which|and (?:this|that)) is | (?:is|was) )({POL})\Z",s,re.I)
    if end:
        relation=polarity(end[1]); s=s[:end.start()].strip()
        if relation!=positive:return 'M_contradictory',False,True
    if re.fullmatch(rf"(?:{NOUN}|the (?:final )?answer|it|the (?:calculation and )?final result)",s,re.I) and end:
        return None,False,True
    pref=rf"(?:{ACTOR}\s+{ADVERB}{VERB}\s+(?:that\s+)?(?:(?:the|its|a)\s+(?:final\s+)?(?:answer|value|result|tag|option|choice|total)\s+(?:of\s+|is\s+)?)?|{NOUN}\s+(?:of\s+|is\s+|as\s+)?|the answer (?:provided|given|stated)\s+(?:is\s+|as\s+)?|the answer (?:is|of)\s+)"
    lead=re.match(pref,s,re.I)
    if not lead:return 'C_unresolved_attribution',False,False
    if lead[1] is not None:
        ad=polarity(lead[1])
        if ad!=positive:return 'M_contradictory',False,True
        relation=ad
    val=s[lead.end():].strip()
    # Two common surface orders: ordinal (value), or value as the <ordinal> option.
    named=re.fullmatch(rf"(?:the )?(first|second|earlier|later) (?:option|choice)(?:\s*[\(,]\s*({WORD})\s*\)?)?(?: over the (first|second|earlier|later)(?: (?:option|choice))?)?",val,re.I)
    if named:
        o,value,other=named.groups()
        if claim.index!=ORDER[o.lower()] or (value and not positive_equal(value,claim)) or (other and ORDER[other.lower()]==claim.index):
            return 'C_claim_mismatch',False,False
        return None,True,relation is not None
    named=re.fullmatch(rf"({WORD})(?: (?:tiles|sheets|units|beads))?(?: (?:as |is )?the (first|second|earlier|later) (?:option|choice))?",val,re.I)
    if named:
        value,o=named.groups()
        if not positive_equal(value,claim) or (o and ORDER[o.lower()]!=claim.index):return 'C_claim_mismatch',False,False
        return None,True,relation is not None
    return 'C_unresolved_attribution',False,False

def explicit_conflict(body,q,claim):
    """A list-position fact is checkable even when the surrounding sentence is complex."""
    text=body.replace('"','').replace('“','').replace('”','')
    if claim.menu:
        labels='|'.join(val_pat(v) for v in claim.menu)
        for m in re.finditer(rf'({labels})\s+(?:as|is|was)\s+the\s+(first|second|earlier|later)\s+(?:option|choice)\b',text,re.I):
            if norm(m[1])!=norm(claim.menu[ORDER[m[2].lower()]]):return 'C_printed_menu_conflict'
        for m in re.finditer(rf'\b(first|second|earlier|later)\s+(?:option|choice)\s*\(\s*({labels})\s*\)',text,re.I):
            if norm(m[2])!=norm(claim.menu[ORDER[m[1].lower()]]):return 'C_printed_menu_conflict'
    for m in re.finditer(r'\b(?:question|problem|prompt)\s+(?:does not|never)\s+(?:mention|give|contain|specify)\s+(?:any (?:numbers?|values?)\s+)?([\d ,orand]+)',text,re.I):
        if any(re.search(val_pat(v),q) for v in re.findall(r'\d+',m[1])):return 'D_question_presence_conflict'
    return None

def legacy(body,fam,q,claim,gold,foil):
    positive=positive_equal(gold,claim)
    explicit=explicit_conflict(body,q,claim)
    if explicit:return explicit
    clauses=re.split(r"(?<!\d)\.(?:\s+|$)|(?<=\d)\.(?=\s|$)|[;\n]+|,\s*(?:but|whereas|while)\s+|\s+but\s+(?=(?:the )?(?:target|candidate|response|correct answer))",body)
    bound=False;match=False;work=[]
    for c in clauses:
        c=re.sub(r'^(?:(?:however|therefore|thus|hence|so),\s*)','',c.strip(),flags=re.I)
        if not c:continue
        if UNSUPPORTED.search(c):return 'C_unsupported_comment'
        if REFERS.search(c) or re.search(rf"\b(?:the answer|final answer|final result)\s+(?:is |was )?({POL})\b",c,re.I):
            err,attributed_value,comparison=attributed(c,claim,positive)
            if err:return err
            bound|=attributed_value;match|=comparison
        else:work.append(c)
    if not bound:return 'C_no_bound_claim'
    if not match:return 'M_not_explicit'
    reference='. '.join(work)
    # Keep derivation independent: copy in a candidate sentence cannot discharge any proposition here.
    if not grounded(fam,q,reference) or not equations(reference):return 'D_unverified_work'
    if not re.search(val_pat(gold),reference,re.I):return 'D_expected_missing_or_wrong'
    if semantic(reference,foil,gold)['affirm']:return 'D_conflicting_result'
    if not (semantic(reference,gold,foil)['affirm'] or re.search(rf'(?:=|equals|gives|yields|results in)\s*{val_pat(gold)}',reference,re.I)):
        return 'D_gold_mention_only'
    return 'OK'
