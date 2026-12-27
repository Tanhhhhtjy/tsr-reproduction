"""Training only. Explicit contradiction veto; no automatic endorsement of unparsed prose."""
import re,unicodedata
def normalize(t):
    return ' '.join(unicodedata.normalize('NFKC',str(t)).casefold().translate(str.maketrans('−–’','--\'')).split())
def veto(body,truth_slot,gold,foil):
    if truth_slot not in (0,1) or normalize(gold)==normalize(foil):raise ValueError('invalid truth')
    s=normalize(body)
    if not s:return ['empty']
    reasons=set()
    neg=r"(?:incorrect(?:ly)?|inaccurate(?:ly)?|wrong(?:ly)?|false|invalid|mistaken|erroneous(?:ly)?|miscalculates?|misidentifies?|fails to|does not (?:match|correctly|give the correct)|not (?:correct|accurate|right|valid)|makes? (?:an? )?(?:error|mistake))\b"
    pos=r"(?:correct(?:ly)?|accurate(?:ly)?|right|valid|not (?:wrong|incorrect)|matches (?:the )?(?:correct|expected|true)|gives the right)\b"
    bridge=r"(?:'s (?:answer|result|choice|conclusion|calculation))?\s*(?:[:\-]\s*)?(?:(?:is|was|seems|appears|gets (?:it|the answer)|gives (?:a |the )?|provides (?:a |the )?|has (?:a |the )?|calculates|answers|concludes)\s*)?(?:clearly |factually |mathematically )?"
    for j,x in enumerate(('a','b')):
        slot=rf"(?:\b(?:response|answer|candidate|option)\s+{x}\b|(?:^|(?<=[.!?;]))\s*{x}\b|\b(?:the )?{'first' if j==0 else 'second'} (?:response|answer|candidate)\b)"
        if re.search(slot+bridge+(neg if j==truth_slot else pos),s):
            reasons.add('true_called_wrong' if j==truth_slot else 'false_called_correct')
        if re.search(r'\b(?:only\s+)?(?:response|candidate|answer)\s+'+x+r'\s+(?:is\s+)?(?:the )?(?:better|superior|preferred|best|winner)\b',s) and j!=truth_slot:
            reasons.add('false_preferred')
    if re.search(r'\bboth(?: (?:answers|responses|candidates))? (?:are |were |answer |calculate )?(?:correct|accurate|incorrect|wrong|invalid|inaccurate|correctly|incorrectly)\b',s):
        reasons.add('both_same_polarity')
    def val(t):
        return r'(?<![\w.+\-])'+re.escape(normalize(t))+r'(?!\w|\.\d)'
    g,f=val(gold),val(foil)
    if re.search(r'\b(?:the )?(?:correct|right|expected|true|actual) (?:final )?(?:answer|value|choice|result|total|option|label)(?: is| should be| must be|:| =)\s*'+f,s) or re.search(f+r'\s+(?:is|would be) (?:the )?(?:correct|right|valid)\b',s):
        reasons.add('foil_endorsed')
    if re.search(g+r'\s+(?:is|would be) (?:incorrect|wrong|invalid|not correct)\b',s) or re.search(f+r'\s*[,]?\s*(?:not|instead of|rather than)\s+'+g,s):
        reasons.add('gold_denied')
    return sorted(reasons)
