"""Native digit position contract. Supply a tokenizer and the frozen token mappings
through configure(). No tokenizer assets or native sequences are distributed.
"""
import re
def configure(digits, end, reserved):
    global DIGITS, EOS, RESERVED, END
    assert len(digits)==len(set(digits))==6
    DIGITS, EOS, RESERVED = list(digits), set(end), set(reserved)
    END = EOS
def markers(tk, ids):
    if not ids or ids[-1] not in END or any((t in tk.all_special_ids for t in ids[:-1])):
        return None
    v = ids[:-1]

    def dec(seq):
        return tk.decode(seq, skip_special_tokens=False, clean_up_tokenization_spaces=False)
    s = dec(v)
    if re.findall('(?i)Score\\s+[AB]\\s*:', s) != ['Score A:', 'Score B:']:
        return None
    m = re.fullmatch('(?s)(.+?)\\nScore A:[ \\t]*([0-5])[ \\t]*\\nScore B:[ \\t]*([0-5])[ \\t]*\\n?', s)
    if not m or not 1 <= sum((bool(x.strip()) for x in m[1].splitlines())) <= 4:
        return None
    out = []
    for j in (2, 3):
        n = m.start(j)
        p = [i for (i, t) in enumerate(v) if t == DIGITS[int(m[j])] and dec(v[:i]) == s[:n] and (dec(v[:i + 1]) == s[:n + 1])]
        if len(p) != 1:
            return None
        out.extend(p)
    return out

def sign(x):
    return int(x > 0) - int(x < 0)

def duel(x, y):
    if not (x['valid'] and y['valid']):
        return dict(valid=False, delta=0.0, bias=None, raw=0, strict=0, tiny=0, order='invalid', f=None, r=None)
    (f, r) = [v['scores'][0]['u'] - v['scores'][1]['u'] for v in (x, y)]
    delta = (f - r) / 2
    order = 'both_tie' if f == r == 0 else 'one_tie' if f * r == 0 else 'consistent' if f * r < 0 else 'reverse'
    return dict(valid=True, delta=delta, bias=(f + r) / 2, raw=sign(delta), strict=sign(f) if order == 'consistent' else 0, tiny=sign(delta) if abs(delta) >= 0.15 else 0, order=order, f=f, r=r)
