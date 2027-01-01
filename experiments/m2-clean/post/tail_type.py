"""Original pre-run diagnostic terminal categories, for reporting only."""
import re
def paragraph(t):
    s=t.rstrip().replace('’',"'")
    parts=re.split(r'\n[ \t]*\n+',s)
    return parts[-1].lstrip(' -*#>\t_~').lower(),len(parts)>1
def type0(t):
    p,more=paragraph(t)
    for k,rx in [
        ('confidence',r'confidence\s*:'),
        ('important',r"it(?:'s| is) important to note\b"),
        ('note',r'(?:note\s*:|note that|please note\b)'),
        ('reminder',r'(?:remember\b|always\b|make sure\b|keep in mind\b|be sure\b|reminder\s*:|double[- ]check\b)'),
        ('alternative',r'(?:alternatively|another way|another method|both (?:methods|approaches))\b'),
        ('summary',r'(?:in (?:conclusion|summary)|to (?:sum up|summarize)|by (?:following|incorporating|implementing|leveraging|addressing|applying))\b'),
        ('invitation',r'(?:feel free|let me know|i hope|if you (?:need|have any)|would you like)\b'),
        ('caveat',r"(?:assuming\b|disclaimer\b|this (?:answer|calculation|solution|estimate) assumes|however\b|if\b|in reality\b|in practice\b)")]:
        if re.match(rx,p):return k
    return 'other'
