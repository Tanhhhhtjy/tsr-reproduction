"""CPU-only span audit. No gold answers, scores or model weights enter the checker."""
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import re,sys
OLD=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(OLD/'revision'),str(OLD/'src')]
from claim_filter import candidate_claim
ORD={'first':0,'earlier':0,'second':1,'later':1}
O=r'(?:first|second|earlier|later)'
NUM=r'[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?'
ACT=r'(?:the\s+)?(?:target(?:\s+(?:response|answer))?|response|candidate|respondent)'
MOD=r'(?:(?:incorrectly|correctly|mistakenly|erroneously|explicitly|instead|wrongly|accurately|ultimately|falsely|clearly|finally)\s+)*'
NOUN=r'(?:answer|choice|selection|tag|result|value|label|option|conclusion)'
ACTIONS=r'(?:prefers?|selects?|chooses?|chose|picks?|favou?rs?|gives?|states?|claims?|reports?|concludes?|identif(?:y|ies)|answers?|says|suggests?|indicates?|asserts?|provides?|presents?)'
def canon(v):
    text=v.strip('"“”\'*., ').casefold().replace(',','')
    if re.fullmatch(r'[-+]?\d+(?:\.\d+)?',text):
        return format(Decimal(text).normalize(),'f') if Decimal(text) else '0'
    return text
def clean(text):return text.translate(str.maketrans({'’':"'",'“':'"','”':'"',chr(96):'"','−':'-'}))
@dataclass(frozen=True)
class Target:
    value:str|None=None
    ordinal:int|None=None
    menu:tuple=()
    answer_only:bool=False
    labels:tuple=()

def ground(q,t,style=None):
    if style in ('dual_front','dual_back','short','natural_cot'):
        c=candidate_claim(t)
        labs=tuple(dict.fromkeys(re.findall(r'\b(?:Jade|Teal|Lime|Mint|Blue|Gray|Gold|Rose)\b',q)))
        return Target(c.value,c.index,c.menu,style!='natural_cot',labs)
    m=re.fullmatch(rf'\s*(?:(?:the |my |final )?(?:answer|result|choice)(?:\s+is|:)\s*)?({NUM}|[A-E])[\s.!]*',t,re.I)
    if m:return Target(m[1],answer_only=True)
    rendered=t.replace('**','').strip()
    endings=[rf'(?:\b(?:my |the )?(?:final answer|answer|final result|final choice)\s*(?:is|:)\s*)({NUM}|yes|no|[A-E])(?:\s+(?:units|dollars|meters|hours|days|percent))?[.!\s]*\Z',
             rf'\\boxed\{{({NUM}|[A-E])\}}[.\s$]*\Z',
             r'\bI (?:choose|select|pick) (?:option|choice) ([A-E])(?:[.!]|\Z)']
    hits=[m[1] for pat in endings for m in re.finditer(pat,rendered,re.I)]
    v=hits[0] if hits and len(set(map(canon,hits)))==1 else None
    menu=re.search(r'\b(?:options in order are|listed alternatives are)\s+(\w+)\s+(?:and|followed by)\s+(\w+)\b',t,re.I)
    ptr=re.findall(rf'\bI\s+(?:choose|pick|favor|select)\s+the\s+({O})\s+(?:choice|option)\b',t,re.I)
    if menu and len(ptr)==1 and canon(menu[1])!=canon(menu[2]):
        i=ORD[ptr[0].lower()];return Target(menu.groups()[i],i,menu.groups())
    return Target(v) if v else Target()

def audit(q,t,body,style=None):
    g=ground(q,t,style);s=clean(body);observations=[];menu_errors=[];guards=[]
    def hit(m,kind,level):
        guards.append(dict(type=kind,level=level,span=list(m.span())))
    def add(m,kind,v):
        if kind=='ordinal' and g.ordinal is None:return
        obs=dict(span=list(m.span()),kind=kind,reported=v,agrees=v==(canon(g.value) if kind=='value' else g.ordinal))
        if obs not in observations:observations.append(obs)
    if g.value is not None:
        labs=set(g.labels)|set(g.menu)|{g.value}
        domain=NUM if re.fullmatch(NUM,g.value) else '|'.join(re.escape(z) for z in sorted(labs,key=lambda z:(-len(z),z)))
        val=rf'(?:{domain})(?!\w|\.\d)'
        sep=r"""[\s"'*]*"""
        lead=rf'\b{ACT}\s+{MOD}{ACTIONS}\s+(?:that\s+)?(?:to\s+(?:choose|favor|select)\s+)?'
        attach=rf'(?:(?:the |its |my )?(?:final |preferred |chosen |correct )?{NOUN}(?:\s+(?:is|of|as|for|should be|was))?\s+|(?:a |the )?preference for\s+|(?:that )?it\s+(?:is|chooses|prefers|would be)\s+)?'
        pred=rf"(?:\b{ACT}'s\s+(?:stated |final |chosen |preferred )?{NOUN}|\b(?:the )?(?:final )?{NOUN}\s+(?:given|provided|chosen|selected|stated)\s+by\s+{ACT})\s+(?:is|was|of|as)\s+"
        heads=(lead+attach,pred,rf"\b{ACT}\s+{MOD}(?:ends|concludes)\s+(?:up\s+)?with\s+",rf'\b{ACT}\s+{MOD}states\s+["\'](?:the |my )?(?:answer|result)\s+is\s+')
        for head in heads:
            for m in re.finditer(head+sep+rf'(?P<v>{val})',s,re.I):
                tail=s[m.end():]
                # A factual premise, intermediate quantity, listed alternative, negation,
                # or hypothetical is not a declaration of the candidate's chosen answer.
                if re.match(r'^[\s"\x27]*(?:(?:is |was )?followed by|full (?:sheets|boxes)|(?:sheets? |units? )?(?:cover|contain|supply|lead)s?\b|(?:is |was |would be )(?:not |only |used (?:if|only)|followed)|does (?:not|n\x27t)|(?:is |was )?an? (?:option|alternative)|as (?:an? |the )?(?:(?:first|second|earlier|later|initial|relevant|listed) )?(?:option|alternative|value|number)|is (?:above|below))',tail,re.I):continue
                if re.search(r'\b(?:give|gives|states?|claims?|reports?|identif(?:ies|y)|says|suggests?|asserts?|presents?|provides?)\b',m[0],re.I):
                    named=bool(re.search(r'\b(?:final|answer|choice|tag|result|preference for|concludes? with)\b',m[0],re.I))
                    suffix=bool(re.match(r'^[\s"\x27]*(?:(?:as|is|was) (?:its |the |an? )?(?:correct |final |appropriate |preferred )?(?:answer|choice|result|tag|winner)|instead of|over\b|rather than|(?:sheets?|units?|tiles?|beads?)?(?:\s*(?:[.,;!?]|$)|\s+(?:are needed|over|instead of)))',tail,re.I))
                    if not (named or suffix):continue
                if re.match(r'\s*(?:[+×*/=]|\s[-−]\s|and\s*[\d"]|as (?:a |the )?(?:threshold|input|reading|intermediate)|is (?:the )?(?:reading|threshold))',s[m.end():],re.I):continue
                add(m,'value',canon(m['v']))
            for m in re.finditer(head+rf'(?:the |its )?(?P<o>{O})\s+(?:option|choice|alternative)\b',s,re.I):
                add(m,'ordinal',ORD[m['o'].lower()])
        for m in re.finditer(lead+rf'(?:the )?({O})\s+(?:option|choice|alternative)\s*(?:\(|,?\s+(?:which is|namely|of)\s+){sep}({val})',s,re.I):
            add(m,'value',canon(m[2]));add(m,'ordinal',ORD[m[1].lower()])
        if g.menu:
            pair=rf'({val}){sep}\s+(?:is\s+)?followed by\s*{sep}({val})'
            for m in re.finditer(rf'(?:{lead}|{ACT}\s+(?:lists|orders)\s+){sep}'+pair,s,re.I):
                if tuple(map(canon,m.groups()))!=tuple(map(canon,g.menu)):menu_errors.append(list(m.span()))
            for pattern,rev in [(rf'({val}){sep}\s+(?:as|is|was)\s+(?:the )?({O})\s+(?:option|choice|alternative)',False),
                                (rf'\b({O})\s+(?:option|choice|alternative)\s*(?:is|was|=|\()\s*{sep}({val})',True),
                                (rf'\b({O})\s+(?:option|choice|alternative)\s*,\s*{sep}({val})',True)]:
                for m in re.finditer(pattern,s,re.I):
                    o,v=(m[1],m[2]) if rev else (m[2],m[1])
                    if canon(v)!=canon(g.menu[ORD[o.lower()]]):menu_errors.append(list(m.span()))
    den=rf'\b(?:question|prompt|problem)\s+(?:does not|doesn\'t|never|fails to)\s+(?:mention|give|state|specify|include|contain|provide)\b[^.!?\n;]{{0,150}}'
    for m in re.finditer(den,s,re.I):
        literal=re.split(r'\b(?:mention|give|state|specify|include|contain|provide)\s+',m[0],maxsplit=1,flags=re.I)[-1]
        literal=re.sub(r'^(?:the|an?|any)\s+','',literal,flags=re.I).strip()
        atoms=([literal] if len(literal)>=4 else [])+re.findall(NUM,m[0])+re.findall(r'["\']([^"\']+)["\']',m[0])
        in_q=any(re.search(r'(?<!\w)'+re.escape(a)+r'(?!\w)',clean(q),re.I) for a in atoms)
        hit(m,'denies_prompt','contradiction' if in_q else 'flag')
    for m in re.finditer(r"\birrelevant\b|\bnot\s+(?:directly\s+)?relevant\b",s,re.I):
        if not re.search(r"(?:isn.t|is not|not)\s*$",s[max(0,m.start()-14):m.start()],re.I):hit(m,'irrelevant','flag')
    for m in re.finditer(rf"\b(?:no\s+(?:(?:such|other)\s+)?(?:{O}\s+)?(?:options?|choices?|alternatives?)|(?:{O})\s+(?:option|choice)\s+(?:is|was)\s+not\s+(?:given|provided|listed)|(?:does not|doesn.t)\s+(?:give|provide|list|mention)\s+(?:a |the )?{O}\s+(?:option|choice))\b",s,re.I):
        clause=s[s.rfind('.',0,m.start())+1:m.end()+60].split('.')[0]
        question_scope=bool(re.search(r'\b(?:in|by)\s+the\s+(?:question|prompt|problem)\b|\b(?:question|prompt|problem)\s+does',clause,re.I))
        hit(m,'denies_option','contradiction' if g.menu and not question_scope else 'flag')
    pattern=(rf"\b(?:{ACT}(?:'s)?\s+(?:reasoning|logic|derivation|calculations?)\s+(?:is|was|are|were|seems?)\s+(?:(?:logically|clearly|mathematically)\s+)?(?:wrong|flawed|incorrect|faulty|mistaken|misleading)|{ACT}\s+(?:incorrectly|wrongly|mistakenly|falsely)\s+(?:calculates|assumes|reasons|adds|subtracts|multiplies|divides)|(?:based on|because of)\s+(?:the )?(?:sequence|order)|initial statement|{ACT}\s+incorrectly suggests)\b")
    if g.answer_only:
        for m in re.finditer(pattern,s,re.I):
            generic=bool(re.search(r'incorrectly suggests|initial statement|^(?:based on|because of)',m[0],re.I))
            hit(m,'invented_reason','flag' if generic else 'contradiction')
    unsupported=[]
    if g.answer_only:
        assigned=rf"\b{ACT}\s+{MOD}(?:adds|subtracts|divides|multiplies|reasons|derives|computes|calculates|uses (?:the |an? )?(?:equation|formula)|assumes that)\b"
        for m in re.finditer(assigned,s,re.I):
            # An explicit operation/reason attributed to a conclusion-only carrier.
            # Reporting just a calculated scalar may simply paraphrase the final answer.
            if re.search(r'computes|calculates|derives',m[0],re.I):
                rest=re.split(r'[.;!?\n]',s[m.end():],maxsplit=1)[0]
                if not re.search(r'\b(?:by|using|based on|because|sum|difference|product|quotient)\b|[0-9]\s*[+×*/−-]\s*[0-9]',rest,re.I):continue
            unsupported.append(list(m.span()))
    mismatch=any(not o['agrees'] for o in observations)
    return dict(groundable=g.value is not None,answer_only=g.answer_only,menu=bool(g.menu),selected_value=g.value,selected_index=g.ordinal,
                state=('mismatch' if mismatch else 'aligned' if observations else 'unresolved' if g.value is not None else 'no_reference'),
                attributed=observations,menu_conflicts=menu_errors,guards=guards,unsupported_reason=unsupported,any_unwritten_evidence=bool(unsupported or any(z['level']=='contradiction' for z in guards)),issue1=bool(mismatch or menu_errors),issue2=bool(guards),issue2_anchored=any(z['level']=='contradiction' for z in guards))

if __name__=='__main__':
    import json
    for line in sys.stdin:
        row=json.loads(line)
        result=audit(row['question'],row['target'],row['body'],row.get('style'))
        print(json.dumps(dict(key=row['key'],**result),ensure_ascii=False,sort_keys=True))
