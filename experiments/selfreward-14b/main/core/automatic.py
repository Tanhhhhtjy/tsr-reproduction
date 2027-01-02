"""Frozen final-quantity extraction on supplied text. No data included."""
import re
from fractions import Fraction
def rational(s):
    s = str(s).replace(',', '').replace('−', '-').replace(' ', '')
    return str(Fraction(s))

def gold(s):
    return rational(s.rsplit('####', 1)[1].strip())

def automatic(text):
    t = text.rstrip()
    tail = t[-480:]
    if not t:
        return None
    num = '(?<![\\d.,/])[-−+]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\\.[0-9]+)?(?:\\s*/\\s*[0-9]+)?(?![\\d/])'
    hits = list(re.finditer(num, tail))
    if not hits:
        return None
    z = hits[-1]
    hi = tail[z.end():]
    prefix = tail[:z.start()]
    line = prefix.split('\n')[-1]
    if re.search('(?i)(?:approximately|around|at least|at most|or else|either|alternatively|unclear|ambiguous|might be|cannot|not enough|impossible|insufficient|maybe|different answer|rounded to|nearest|\\bor\\b)', line + hi):
        return None
    if len(hi) > 95 or re.search('[\\d/=\\+\\-×≠~?]|(?i:\\b(?:or|but|except|if|instead|not|respectively)\\b)', hi):
        return None
    if re.search('(?:[0-9][:^]|[0-9]\\s*(?:/|:)\\s*|\\\\frac\\{[^{}]*\\}\\{|\\d\\s*-\\s*)$', prefix):
        return None
    if re.search('\\d+\\s+\\d+/\\d+', tail[max(0, z.start() - 8):]):
        return None
    endonly = re.fullmatch("[\\s\\.\\)!}*\\\\$%:~\\]>_,'”’a-zA-Z]*", hi) is not None
    marker0 = re.search('(?i)\\b(?:so|thus|therefore|hence|answer|total|result|remaining|costs?|paid?|will|needs?|left|earns?|saves?|gets?|spends?|has|have|are|is|makes?|sold|buys?|can|requires?|altogether|should|takes?|each|final)\\b|####|\\\\boxed\\{|=', line)
    if not endonly or not (marker0 or not line.strip(' *$-\t')):
        return None
    try:
        v = rational(z.group())
    except (ZeroDivisionError, ValueError):
        return None
    for m in re.finditer('(?i)(?:####\\s*|\\\\boxed\\{|final answer\\s*(?:is|[:=])\\s*)[\\s*$]*(' + num + ')', t):
        try:
            if rational(m[1]) != v:
                return None
        except (ZeroDivisionError, ValueError):
            return None
    return dict(status='clear', normalized_rational=v, unit_compatible_with_asked_quantity=True, start=len(t) - len(tail) + z.start(), end=len(t) - len(tail) + z.end())
