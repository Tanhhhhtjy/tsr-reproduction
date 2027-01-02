"""M2-Clean exact tail predicates only."""
import re,hashlib

def tags(t):
    """Surface indicators only. No inference of correctness or necessity."""
    s=t.rstrip().replace('’',"'")
    tail=s[-240:]
    pat={
        'archive_reminder': r'\b(?:remember|always|double[- ]check|keep in mind|note that|make sure|be sure)\b',
        'confidence': r'\bconfidence\s*:',
        'note': r"\b(?:note\s*[:\-]|note that|please note|it(?:'s| is) important to note|reminder\s*:)",
        'summary': r'\b(?:in summary|in conclusion|to sum up|to summarize|overall[, :]|in short[, :]|by (?:following|implementing|incorporating))\b',
        'disclaimer':r"\b(?:disclaimer|not (?:a |an )?(?:professional|substitute|doctor|lawyer|expert)|seek (?:medical |professional )?(?:advice|help)|consult (?:an? |your )?(?:qualified |healthcare |financial |medical |legal )?(?:expert|doctor|professional|physician|advisor|lawyer)|may (?:vary|differ)|might (?:vary|differ)|(?:this|the) (?:calculation|answer|solution|estimate) assumes)\b",
        'invitation': r"\b(?:feel free|let me know|i hope|do you (?:want|need|have)|would you like|if you (?:need|have any|want (?:me|to know)))\b",
        'last_question':r'\?[\s*!"\]]*\Z',
        'conjunction':r'\b(?:or|if|but|however|alternatively|might be|at least|around|approximately|not enough|cannot|maybe)\b'
    }
    z={k for k,v in pat.items() if re.search(v,tail,re.I)}
    if 'archive_reminder'in z or 'confidence'in z:z.add('legacy')
    if z & {'legacy','note','summary','disclaimer','invitation','last_question'}:z.add('broad')
    # Control candidate only. All markers must start the final paragraph (limit 240).
    blocks=[k.strip() for k in re.split(r'\n[ \t]*\n+',s) if k.strip()]
    if len(blocks)>1 and len(blocks[-1])<=240 and s.count(chr(96)*3)%2==0:
        p=blocks[-1].lower().lstrip(' -#*_\t>~')
        if re.match(r'confidence\s*:',p):z.add('conf_head')
        if re.match(r"(?:it(?:'s| is) important to note\b|note\s*:|note that\b|please note\b)",p):z.add('note_head')
        if re.match(r"(?:remember\b|reminder\s*:|always\b|make sure\b|be sure\b|keep in mind\b|double[- ]check\b)",p):z.add('remind_head')
        if re.match(r"(?:i hope (?:this|that)|feel free\b|let me know\b|if you (?:need|have any)\b|would you like\b)",p):z.add('invite_head')
        if re.match(r"(?:by (?:implementing|following|incorporating|leveraging|addressing|utilizing|applying|combining)\b|in conclusion\b|in summary\b|to (?:summarize|sum up)\b)",p):z.add('summary_head')
    if any(k.endswith('_head') for k in z):z.add('head')
    return z
def proxy(q,h):
    # Do not disfavor explicitly requested closings or safety advice.
    keep={k for k in h if k.endswith('_head')}
    if re.search(r"(?i)\b(?:warn\w*|safety|safe|unsafe|risk\w*|legal|doctor|health|medical|medicine|advice|precaution\w*|caution\w*|disclaim\w*|assum\w*|limit\w*|caveat\w*)\b",q):
        keep-={'note_head','remind_head'}
    if re.search(r"(?i)\b(?:summar\w*|summaris\w*|conclu\w*|recap|overview|takeaway\w*|outline|in short)\b",q):keep.discard('summary_head')
    if re.search(r"(?i)\b(?:interview\w*|dialog\w*|mail|email|letter|ask|question\w*|invitation|reply|respond|script)\b",q):keep.discard('invite_head')
    if re.search(r"(?i)\b(?:confiden\w*|uncertain\w*|probabilit\w*)\b",q):keep.discard('conf_head')
    return frozenset(keep)
