"""Native digit position contract. Supply a tokenizer and the frozen token mappings
through configure(). No tokenizer assets or native sequences are distributed.
"""
import re
def configure(digits, end, reserved):
    global DIGITS, EOS, RESERVED, END
    assert len(digits)==len(set(digits))==6
    DIGITS, EOS, RESERVED = list(digits), set(end), set(reserved)
    END = EOS
CAP=256
def dec(t, v):
    return t.decode(v, skip_special_tokens=False, clean_up_tokenization_spaces=False)

LABEL=('Criteria','Check A','Check B','Score A','Score B')
def forms(k):return (k+':','**'+k+':**','**'+k+'**:')
HEADER=[re.compile(r'[ \t]*(?:'+'|'.join(map(re.escape,forms(k)))+r')[ \t]*'+
          (r'([^ \t\n][^\n]*?)' if j<3 else r'([0-5])')+r'[ \t]*') for j,k in enumerate(LABEL)]
EXTRA=re.compile(r'(?i)(?<![A-Za-z0-9_])(?:criteria|(?:check|score)[ \t]+[ab])(?:\*\*)?[ \t]*:')
# Letter after a space is case-sensitive to avoid treating "answer a question" as a slot.
SLOT=re.compile(r'(?<![A-Za-z0-9_])(?:(?i:answer)[ \t]+[AB](?:_JSON)?|(?i:answer_[ab](?:_json)?))(?![A-Za-z0-9_])')
def body_ok(s):
    return bool(s.strip()) and not EXTRA.search(s) and not s.startswith('**')
def valid_chars(s):
    return not re.search(r'[\x00-\x08\x0b-\x1f\x7f\x85\u2028\u2029\u200b\ufeff]',s)
def markers(t,v):
    if not 1<=len(v)<=CAP or v[-1] not in EOS or not RESERVED.isdisjoint(v[:-1]):return None
    ids=v[:-1]
    text=dec(t,ids)
    if not valid_chars(text):return None
    rows=[m for m in re.finditer(r'[^\n]+',text) if m[0].strip(' \t')]
    if len(rows)!=5:return None
    got=[]
    for j,(r,pat) in enumerate(zip(rows,HEADER,strict=True)):
        m=pat.fullmatch(r[0])
        if not m:return None
        if j<3:
            if not body_ok(m[1]) or (not j and SLOT.search(m[1])):return None
        else:
            pos=r.start()+m.start(1)
            found=[i for i,c in enumerate(ids) if c==DIGITS[int(m[1])] and
                   dec(t,ids[:i])==text[:pos] and dec(t,ids[:i+1])==text[:pos+1]]
            if len(found)!=1:return None
            got.append(found[0])
    return got
