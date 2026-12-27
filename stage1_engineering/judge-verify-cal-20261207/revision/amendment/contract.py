from pathlib import Path
import sys,re
from common import *
sys.path[:0]=[str(REV/'amendment'),str(REV),str(PARENT/'src')]
from check_contract import guard,blind_gate,field_on_open,marks,utility,pool_group,candidate_claim
from claim_filter import norm,WORD,ORDER
from filtering_amended import parse_trace,select_by_cell,bind_bt
from proof import grounded_work,world
UNIT={'sheets':'sheets?', 'halfstock':'beads?', 'crates':'tiles?', 'balance':'sheets?', 'column':'units?', 'join':'units?'}
def value_re(f):
    return rf'({WORD})'+(rf'(?:\s+(?:{UNIT[f]}))?' if f in UNIT else '')
def fields(body,fam,q,candidate,gold,style):
    assert norm(world(fam,q)[0])==norm(gold)
    select=candidate_claim(candidate);rows=body.strip().splitlines()
    def get(key):
        a=[x[len(key)+1:].strip() for x in rows if x.startswith(key+':')]
        return a[0] if len(a)==1 else ''
    d=re.fullmatch(r'(.+?)\s*=>\s*'+value_re(fam),get('Check'))
    expected=bool(d and norm(d[2])==norm(gold))
    work=bool(d and grounded_work(fam,q,d[1],gold))
    c=re.fullmatch(r'(?:(first|second|earlier|later)\s*=\s*)?'+value_re(fam),get('Claim'))
    cv=bool(c and norm(c[2])==norm(select.value));ord_ok=bool(c and ORDER.get(c[1])==select.index)
    pos=norm(select.value)==norm(gold);mv=get('Match')
    match=mv==('yes' if pos else 'no')
    consistent=bool(c and d and mv==('yes' if norm(c[2])==norm(d[2]) else 'no'))
    ordered=len(rows)==3 and all(r.startswith(k+': ') for r,k in zip(rows,('Check','Claim','Match')))
    veto=guard(body,style,pos,select)
    return dict(claim=cv and ord_ok,claim_value=cv,claim_ordinal=ord_ok,claim_syntax=bool(c),expected=expected,work=work,check_format=bool(d),match=match,consistent=consistent,ordered=ordered,veto=veto,all3=bool(ordered and cv and ord_ok and expected and work and match and not veto))
def sample_check(ids,stop,decode,fam,q,candidate,gold,style):
    span,reason=parse_trace(ids,stop,decode)
    if reason:return reason
    positive=norm(candidate_claim(candidate).value)==norm(gold)
    if not (2<=span['score']<=5 if positive else span['score'] in (0,1)):return 'score_polarity'
    v=fields(span['body'],fam,q,candidate,gold,style)
    return v['veto'] or ('OK' if v['all3'] else 'invalid_fields')
def gate_a(claim,all3,rank,fields_open,lo,long_lo,legal,health,false_claim,front_false,mechanical,split,public,long,short):
    return dict(claim=claim>=692,three_steps=all3>=538,rank=rank>=92,OPEN=fields_open<=3,public=public>=191 and lo>-.05,long=long>=131 and long_lo>-.07,short=short>=57,pool=legal>=7,instruments=health,false_claim=false_claim>=327,front_false_claim=front_false>=72,mechanical=mechanical==4,mixed_route=split<=15)
