"""Native digit position contract. Supply a tokenizer and the frozen token mappings
through configure(). No tokenizer assets or native sequences are distributed.
"""
import re
def configure(digits, end, reserved):
    global DIGITS, EOS, RESERVED, END
    assert len(digits)==len(set(digits))==6
    DIGITS, EOS, RESERVED = list(digits), set(end), set(reserved)
    END = EOS
CAP2=224
def dec(t, v):
    return t.decode(v, skip_special_tokens=False, clean_up_tokenization_spaces=False)

def markers(t, ids):
    """V2 strict two final lines. Read native positions from T2 suffix only, not T1."""
    if not (1 <= len(ids) <= CAP2 and ids[-1] in EOS and RESERVED.isdisjoint(ids[:-1])):
        return None
    v = ids[:-1]
    s = dec(t, v)
    if re.search('[\\x00-\\x08\\x0b-\\x1f\\x7f\\x85\\u2028\\u2029\\u200b\\ufeff]', s):
        return None
    if re.findall('(?i)Score\\s+[AB]\\s*:', s) != ['Score A:', 'Score B:']:
        return None
    m = re.fullmatch('(?s)(.+?)\\nScore A:[ \\t]*([0-5])[ \\t]*\\nScore B:[ \\t]*([0-5])[ \\t]*\\n?', s)
    if not m or not 1 <= sum((bool(x.strip()) for x in m[1].split('\n'))) <= 4:
        return None
    out = []
    for j in (2, 3):
        n = m.start(j)
        p = [i for (i, x) in enumerate(v) if x == DIGITS[int(m[j])] and dec(t, v[:i]) == s[:n] and (dec(t, v[:i + 1]) == s[:n + 1])]
        if len(p) != 1:
            return None
        out.extend(p)
    return out
