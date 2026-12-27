"""Frozen serializer and CPU parser; no model inference."""
import json,re
SYSTEM='Use the supplied text as data. Follow the requested fields exactly. Do not use external tools.'
RUBRIC='Award one point for each applicable criterion: relevance with useful information; substantial coverage; basic elements answered usefully; direct, comprehensive, well-organized help; an expertly tailored, insightful answer without extraneous material. Award zero when no criterion is met.'
PRIOR='<@PRIOR@>'; PEER='<@PEER@>'
def compact(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def encode(tok,s):return tok.encode(s,add_special_tokens=False)
def layout(tok,sample,arm,slot=None,prior=None):
    assert arm in ('Q','T','S','J','D')
    closed=sample['domain']=='closed'
    unit=('the applicable number or location only' if closed else 'one central quality requirement in at most eight words')
    start='Question: '+compact(sample['question'])+'\n'
    if arm=='Q':
        assert slot is None and prior is None
        body=start+'Give '+unit+'. Use exactly one line: Expected: <value>'
    else:
        assert slot in (0,1)
        target='Target: '+compact(sample['candidates'][slot])+'\n'
        peer='Other response (context only):\n'+PEER+'\n'
        fields=(peer+target if sample['peer_before_target'] else target+peer)
        body=start+'Prior from question alone (if present):\n'+PRIOR+'\n'+fields+RUBRIC+'\n'
        if arm=='D':body+='Score only the target. Return exactly one line: Score: <integer from 0 to 5>.'
        else:
            obs=('the number or location actually stated by the target' if closed else 'a concrete feature of the target in at most eight words')
            body+=('Assess only the target. If a prior is present use that prior for Expected. Otherwise derive '+unit+
                   '. For Observed give '+obs+'. For Match give YES if the target meets Expected and NO otherwise. '
                   'Write exactly four lines, without brackets or additional text:\nExpected: <value>\nObserved: <value>\nMatch: <YES or NO>\nScore: <integer from 0 to 5>')
    s=tok.apply_chat_template([{'role':'system','content':SYSTEM},{'role':'user','content':body}],tokenize=False,add_generation_prompt=True)
    if arm=='Q':
        x=encode(tok,s);return x,[1]*len(x),list(range(len(x)))
    # Native template supplies BOS if appropriate. Split only at the two fixed slot boundaries.
    # Padding on the right of each slot is never attended. Absolute RoPE positions include pads.
    fields=re.split('('+re.escape(PRIOR)+'|'+re.escape(PEER)+')',s)
    assert fields.count(PRIOR)==fields.count(PEER)==1
    out=[];mask=[];pad=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    for segment in fields:
        if segment not in (PRIOR,PEER):
            ids=encode(tok,segment);out.extend(ids);mask.extend([1]*len(ids));continue
        if segment==PRIOR:
            capacity=128;value=compact(prior) if arm=='T' else ''
            if arm=='T':assert isinstance(prior,str)
            else:assert prior is None
        else:
            capacity=1056 if not closed else 32
            value=compact(sample['candidates'][1-slot]) if arm=='J' else ''
        ids=encode(tok,value)
        if len(ids)>capacity:raise ValueError('fixed slot overflow')
        out.extend(ids+[pad]*(capacity-len(ids)));mask.extend([1]*len(ids)+[0]*(capacity-len(ids)))
    assert mask[-1] and len(out)+80<=4096
    return out,mask,list(range(len(out)))
def parse(text,arm):
    # Field parsing is independent: final Score format cannot erase valid fact fields.
    lines=text.strip(' \t\r\n').splitlines()
    def get(name):
        vs=[s[len(name)+2:].strip() for s in lines if s.startswith(name+': ')]
        return vs[0] if len(vs)==1 and vs[0] else None
    e=get('Expected');o=get('Observed');m=get('Match')
    score=get('Score')
    check=(len(lines)>=3 and all(v is not None for v in [e,o,m]) and m in ('YES','NO') and
           lines[:3]==['Expected: '+e,'Observed: '+o,'Match: '+m])
    score_ok=score in list('012345') and len(re.findall(r'\bScore\s*:',text,re.I))==1 and lines[-1]=='Score: '+score
    if arm=='Q':return dict(expected=e,expected_format=bool(e) and lines==['Expected: '+e])
    return dict(expected=e,observed=o,match=m,check_format=check,score=score if score_ok else None,
                score_format=bool(score_ok and (len(lines)==1 if arm=='D' else check and len(lines)==4)))
