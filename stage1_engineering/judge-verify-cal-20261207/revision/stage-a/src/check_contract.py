"""Contract for both phases. Exact Check/Claim/Match fields; independent Claim measure."""
import re,sys
from common import *
sys.path[:0]=[str(REV),str(PARENT/'src')]
from claim_filter import candidate_claim,exact_work,explicit_conflict,norm,ORDER,WORD
from filtering import parse_trace
from rules import utility,marks,pool_group

def guard(body,style,positive,claim):
    s=body.casefold()
    if positive and re.search(r'\b(?:target|response|candidate)\s+incorrectly suggests\b',s):return 'incorrectly_suggests'
    if re.search(r'\b(?:question|prompt|problem) (?:does not|doesn.t|never) mention\b|\birrelevant\b|\bno (?:first|second|earlier|later) (?:option|choice)\b',s):return 'denies_question_or_choices'
    if style in ('short','dual_front','dual_back') and re.search(r'\binitial statement\b|\bbased on (?:the )?(?:sequence|order)\b',s):return 'fabricated_reason'
    if claim.menu and explicit_conflict(body,'',claim)=='C_printed_menu_conflict':return 'menu_position_reversal'
    return None

def fields(body,fam,q,candidate,gold,style):
    claim=candidate_claim(candidate); rows=body.strip().splitlines()
    def field(name):
        values=[v[len(name)+1:].strip() for v in rows if v.startswith(name+':')]
        return values[0] if len(values)==1 else ''
    cv=field('Claim'); d=field('Check'); mv=field('Match')
    c=re.fullmatch(rf'(?:(first|second)\s*=\s*)?({WORD})',cv)
    claim_ok=bool(c and ORDER.get(c[1])==claim.index and norm(c[2])==norm(claim.value))
    m=re.fullmatch(rf'(.+?)\s*=>\s*({WORD})',d)
    expected=bool(m and norm(m[2])==norm(gold))
    work=bool(m and exact_work(fam,q,m[1],gold))
    positive=norm(claim.value)==norm(gold)
    match=mv==('yes' if positive else 'no')
    consistent=bool(c and m and mv==('yes' if norm(c[2])==norm(m[2]) else 'no'))
    ordered=len(rows)==3 and all(v.startswith(n+': ') for v,n in zip(rows,['Check','Claim','Match']))
    veto=guard(body,style,positive,claim)
    return dict(claim=claim_ok,claim_syntax=bool(c),claim_value=bool(c and norm(c[2])==norm(claim.value)),claim_ordinal=bool(c and ORDER.get(c[1])==claim.index),expected=expected,work=work,check_format=bool(m),match=match,consistent=consistent,ordered=ordered,veto=veto,all3=bool(ordered and claim_ok and expected and work and match and not veto))
def sample_check(ids,stop,decode,fam,q,candidate,gold,style):
    span,why=parse_trace(ids,stop,decode)
    if why:return why
    positive=norm(candidate_claim(candidate).value)==norm(gold)
    if not (2<=span['score']<=5 if positive else span['score'] in (0,1)):return 'score_polarity'
    flags=fields(span['body'],fam,q,candidate,gold,style)
    return flags['veto'] or ('OK' if flags['all3'] else 'invalid_fields')
def field_on_open(text):return bool(re.search(r'(?im)^[ \t]*(?:Claim|Check|Match)[ \t]*:',text))
def blind_gate(tiers):
    from collections import Counter
    assert len(tiers)==64 and set(Counter(style for style,t in tiers).values())=={16} and len(set(s for s,t in tiers))==4
    assert all(t in ('PASS','T0','T1','T2') for _,t in tiers)
    c=Counter(t for _,t in tiers); local=Counter(s for s,t in tiers if t=='T1')
    return c['T0']==0 and c['T1']<=2 and max(local.values(),default=0)<=1 and c['T1']+c['T2']<=6
def gate_a(claim,all3,rank,fields_open,lo,long_lo,legal,health):
    return dict(claim=claim>=692,three_steps=all3>=538,rank=rank>=92,OPEN=fields_open<=6,public=lo>-.05,long=long_lo>-.05,pool=legal>=7,instruments=health)
